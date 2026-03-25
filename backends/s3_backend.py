"""S3 Backend - Maps S3 object storage to a virtual filesystem.

Supports S3-compatible endpoints (AWS S3, MinIO, Cloudflare R2, etc.).
"""

from fnmatch import fnmatch

import boto3
from botocore.exceptions import ClientError

from deepagents.backends.protocol import (
    BackendProtocol,
    EditResult,
    FileDownloadResponse,
    FileInfo,
    FileUploadResponse,
    GrepMatch,
    WriteResult,
)


CONTENT_TYPES = {
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".json": "application/json",
    ".py": "text/x-python",
    ".js": "application/javascript",
    ".ts": "application/typescript",
    ".html": "text/html",
    ".css": "text/css",
    ".yaml": "application/x-yaml",
    ".yml": "application/x-yaml",
    ".xml": "application/xml",
}


class S3Backend(BackendProtocol):
    """Backend that reads/writes files from S3-compatible object storage."""

    def __init__(
        self,
        bucket: str,
        prefix: str = "",
        region: str = "us-west-2",
        endpoint_url: str | None = None,
        access_key_id: str | None = None,
        secret_access_key: str | None = None,
        force_path_style: bool = False,
    ) -> None:
        self.bucket = bucket
        self.prefix = prefix.strip("/")
        config = None
        if force_path_style:
            from botocore.config import Config
            config = Config(s3={"addressing_style": "path"})
        kwargs: dict = {"region_name": region}
        if endpoint_url:
            kwargs["endpoint_url"] = endpoint_url
        if access_key_id and secret_access_key:
            kwargs["aws_access_key_id"] = access_key_id
            kwargs["aws_secret_access_key"] = secret_access_key
        if config:
            kwargs["config"] = config
        self._client = boto3.client("s3", **kwargs)

    def _path_to_key(self, path: str) -> str:
        """Convert virtual path to S3 key."""
        clean = path.lstrip("/")
        if self.prefix:
            return f"{self.prefix}/{clean}"
        return clean

    def _key_to_path(self, key: str) -> str:
        """Convert S3 key to virtual path."""
        if self.prefix and key.startswith(self.prefix + "/"):
            key = key[len(self.prefix) + 1 :]
        return "/" + key

    def _get_content_type(self, path: str) -> str:
        for ext, ct in CONTENT_TYPES.items():
            if path.endswith(ext):
                return ct
        return "text/plain"

    # --- BackendProtocol implementation ---

    def ls_info(self, path: str) -> list[FileInfo]:
        prefix = self._path_to_key(path)
        if not prefix.endswith("/"):
            prefix += "/"
        # Root case
        if prefix == "/":
            prefix = self.prefix + "/" if self.prefix else ""

        try:
            resp = self._client.list_objects_v2(
                Bucket=self.bucket, Prefix=prefix, Delimiter="/"
            )
        except ClientError:
            return []

        results: list[FileInfo] = []
        # Directories (common prefixes)
        for cp in resp.get("CommonPrefixes", []):
            dir_path = self._key_to_path(cp["Prefix"].rstrip("/"))
            results.append(FileInfo(path=dir_path, is_dir=True))
        # Files
        for obj in resp.get("Contents", []):
            if obj["Key"] == prefix:
                continue  # skip the directory marker itself
            fpath = self._key_to_path(obj["Key"])
            modified = obj.get("LastModified")
            results.append(
                FileInfo(
                    path=fpath,
                    is_dir=False,
                    size=obj.get("Size", 0),
                    modified_at=modified.isoformat() if modified else None,
                )
            )
        return results

    def read(self, file_path: str, offset: int = 0, limit: int = 2000) -> str:
        key = self._path_to_key(file_path)
        try:
            resp = self._client.get_object(Bucket=self.bucket, Key=key)
            content = resp["Body"].read().decode("utf-8")
        except ClientError as e:
            code = e.response["Error"]["Code"]
            if code in ("NoSuchKey", "404"):
                return f"Error: file not found '{file_path}'"
            return f"Error reading '{file_path}': {e}"

        lines = content.split("\n")
        selected = lines[offset : offset + limit]
        result = []
        for i, line in enumerate(selected, start=offset + 1):
            result.append(f"     {i}\t{line}")
        return "\n".join(result)

    def grep_raw(
        self, pattern: str, path: str | None = None, glob_pattern: str | None = None
    ) -> list[GrepMatch] | str:
        all_keys = self._list_all_keys(path)
        matches: list[GrepMatch] = []
        for key in all_keys:
            fpath = self._key_to_path(key)
            if glob_pattern and not fnmatch(fpath, glob_pattern):
                continue
            try:
                resp = self._client.get_object(Bucket=self.bucket, Key=key)
                content = resp["Body"].read().decode("utf-8")
            except (ClientError, UnicodeDecodeError):
                continue
            for i, line in enumerate(content.split("\n"), start=1):
                if pattern in line:
                    matches.append(GrepMatch(path=fpath, line=i, text=line))
        return matches

    def glob_info(self, pattern: str, path: str = "/") -> list[FileInfo]:
        all_keys = self._list_all_keys(path)
        results: list[FileInfo] = []
        seen_dirs: set[str] = set()
        for key in all_keys:
            fpath = self._key_to_path(key)
            if fnmatch(fpath, pattern):
                results.append(FileInfo(path=fpath, is_dir=False))
            # Check parent directories
            parts = fpath.strip("/").split("/")
            for i in range(1, len(parts)):
                dir_path = "/" + "/".join(parts[:i])
                if dir_path not in seen_dirs and fnmatch(dir_path, pattern):
                    results.append(FileInfo(path=dir_path, is_dir=True))
                    seen_dirs.add(dir_path)
        return results

    def write(self, file_path: str, content: str) -> WriteResult:
        key = self._path_to_key(file_path)
        # Check if file already exists
        try:
            self._client.head_object(Bucket=self.bucket, Key=key)
            return WriteResult(error=f"File already exists: '{file_path}'")
        except ClientError:
            pass
        try:
            self._client.put_object(
                Bucket=self.bucket,
                Key=key,
                Body=content.encode("utf-8"),
                ContentType=self._get_content_type(file_path),
            )
            return WriteResult(path=file_path, files_update=None)
        except ClientError as e:
            return WriteResult(error=f"Error writing '{file_path}': {e}")

    def edit(
        self,
        file_path: str,
        old_string: str,
        new_string: str,
        replace_all: bool = False,
    ) -> EditResult:
        key = self._path_to_key(file_path)
        try:
            resp = self._client.get_object(Bucket=self.bucket, Key=key)
            content = resp["Body"].read().decode("utf-8")
        except ClientError:
            return EditResult(error=f"File not found: '{file_path}'")

        count = content.count(old_string)
        if count == 0:
            return EditResult(error=f"String not found in '{file_path}'")
        if not replace_all and count > 1:
            return EditResult(
                error=f"Multiple occurrences ({count}) found. Use replace_all=True."
            )

        new_content = content.replace(old_string, new_string) if replace_all else content.replace(old_string, new_string, 1)
        self._client.put_object(
            Bucket=self.bucket,
            Key=key,
            Body=new_content.encode("utf-8"),
            ContentType=self._get_content_type(file_path),
        )
        return EditResult(
            path=file_path,
            files_update=None,
            occurrences=count if replace_all else 1,
        )

    def delete(self, file_path: str) -> None:
        """Delete a file from S3 (used by seed.py for re-seeding)."""
        key = self._path_to_key(file_path)
        try:
            self._client.delete_object(Bucket=self.bucket, Key=key)
        except ClientError:
            pass

    def upload_files(
        self, files: list[tuple[str, bytes]]
    ) -> list[FileUploadResponse]:
        results = []
        for fpath, data in files:
            key = self._path_to_key(fpath)
            try:
                self._client.put_object(
                    Bucket=self.bucket,
                    Key=key,
                    Body=data,
                    ContentType=self._get_content_type(fpath),
                )
                results.append(FileUploadResponse(path=fpath))
            except ClientError:
                results.append(
                    FileUploadResponse(path=fpath, error="permission_denied")
                )
        return results

    def download_files(self, paths: list[str]) -> list[FileDownloadResponse]:
        results = []
        for fpath in paths:
            key = self._path_to_key(fpath)
            try:
                resp = self._client.get_object(Bucket=self.bucket, Key=key)
                content = resp["Body"].read()
                results.append(FileDownloadResponse(path=fpath, content=content))
            except ClientError:
                results.append(
                    FileDownloadResponse(path=fpath, error="file_not_found")
                )
        return results

    # --- Helpers ---

    def _list_all_keys(self, path: str | None = None) -> list[str]:
        """List all object keys under the given path."""
        prefix = self._path_to_key(path or "/")
        if not prefix.endswith("/"):
            prefix += "/"
        if prefix == "/":
            prefix = self.prefix + "/" if self.prefix else ""

        keys: list[str] = []
        kwargs: dict = {"Bucket": self.bucket, "Prefix": prefix}
        while True:
            try:
                resp = self._client.list_objects_v2(**kwargs)
            except ClientError:
                break
            for obj in resp.get("Contents", []):
                if not obj["Key"].endswith("/"):
                    keys.append(obj["Key"])
            if not resp.get("IsTruncated"):
                break
            kwargs["ContinuationToken"] = resp["NextContinuationToken"]
        return keys

    def write_force(self, file_path: str, content: str) -> WriteResult:
        """Write a file, overwriting if it exists (used by seed.py)."""
        key = self._path_to_key(file_path)
        try:
            self._client.put_object(
                Bucket=self.bucket,
                Key=key,
                Body=content.encode("utf-8"),
                ContentType=self._get_content_type(file_path),
            )
            return WriteResult(path=file_path, files_update=None)
        except ClientError as e:
            return WriteResult(error=f"Error writing '{file_path}': {e}")
