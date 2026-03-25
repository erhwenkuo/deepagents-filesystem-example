"""SQLite Backend - Presents a SQLite database as a virtual filesystem.

Virtual path mapping:
  /users/{slug}.json   -> User profile from users table
  /history/{slug}.md   -> Conversation history from conversations table
"""

import json
import re
import sqlite3
from datetime import datetime, timezone
from fnmatch import fnmatch
from pathlib import Path

from deepagents.backends.protocol import (
    BackendProtocol,
    EditResult,
    FileDownloadResponse,
    FileInfo,
    FileUploadResponse,
    GrepMatch,
    WriteResult,
)


class SQLiteBackend(BackendProtocol):
    """Backend that maps SQLite data to a virtual filesystem."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self) -> None:
        cur = self._conn.cursor()
        cur.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                slug TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                email TEXT,
                role TEXT,
                company TEXT,
                industry TEXT,
                team_size INTEGER,
                interests TEXT,
                current_tools TEXT,
                budget TEXT,
                decision_timeline TEXT,
                requirements TEXT,
                created_at TEXT DEFAULT (datetime('now')),
                updated_at TEXT DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_slug TEXT NOT NULL,
                date TEXT,
                title TEXT,
                notes TEXT,
                created_at TEXT DEFAULT (datetime('now')),
                FOREIGN KEY (user_slug) REFERENCES users(slug)
            );

            CREATE INDEX IF NOT EXISTS idx_conversations_user_slug
                ON conversations(user_slug);
        """)
        self._conn.commit()

    # --- Public mutation methods (used by seed.py) ---

    def upsert_user(self, data: dict) -> None:
        cur = self._conn.cursor()
        cols = list(data.keys())
        placeholders = ", ".join(["?"] * len(cols))
        updates = ", ".join(f"{c} = excluded.{c}" for c in cols if c != "slug")
        sql = (
            f"INSERT INTO users ({', '.join(cols)}) VALUES ({placeholders}) "
            f"ON CONFLICT(slug) DO UPDATE SET {updates}, updated_at = datetime('now')"
        )
        cur.execute(sql, [data[c] for c in cols])
        self._conn.commit()

    def add_conversation(self, user_slug: str, conv: dict) -> None:
        cur = self._conn.cursor()
        cur.execute(
            "INSERT INTO conversations (user_slug, date, title, notes) VALUES (?, ?, ?, ?)",
            (user_slug, conv["date"], conv["title"], json.dumps(conv["notes"])),
        )
        self._conn.commit()

    def clear(self) -> None:
        cur = self._conn.cursor()
        cur.execute("DELETE FROM conversations")
        cur.execute("DELETE FROM users")
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    # --- Path parsing ---

    def _parse_path(self, path: str) -> dict | None:
        """Parse virtual path into routing info."""
        path = path.rstrip("/")
        if path in ("", "/"):
            return {"type": "root"}
        if path == "/users":
            return {"type": "dir", "dir": "users"}
        if path == "/history":
            return {"type": "dir", "dir": "history"}
        m = re.match(r"^/users/([^/]+)\.json$", path)
        if m:
            return {"type": "user", "slug": m.group(1)}
        m = re.match(r"^/history/([^/]+)\.md$", path)
        if m:
            return {"type": "history", "slug": m.group(1)}
        return None

    # --- Data conversion ---

    def _user_to_json(self, row: sqlite3.Row) -> str:
        data = dict(row)
        data["id"] = data.pop("slug")
        data.pop("id", None)
        for field in ("interests", "current_tools", "requirements"):
            val = data.get(field)
            if val:
                try:
                    data[field] = json.loads(val)
                except (json.JSONDecodeError, TypeError):
                    pass
        return json.dumps(data, indent=2, ensure_ascii=False)

    def _conversations_to_markdown(self, slug: str, rows: list[sqlite3.Row]) -> str:
        if not rows:
            return f"# Conversation History: {slug}\n\nNo conversations recorded.\n"
        lines = [f"# Conversation History: {slug}\n"]
        for row in rows:
            lines.append(f"## {row['date']} - {row['title']}\n")
            try:
                notes = json.loads(row["notes"])
            except (json.JSONDecodeError, TypeError):
                notes = [row["notes"]] if row["notes"] else []
            for note in notes:
                lines.append(f"- {note}")
            lines.append("")
        return "\n".join(lines)

    def _get_all_slugs(self) -> list[str]:
        cur = self._conn.cursor()
        return [r["slug"] for r in cur.execute("SELECT slug FROM users ORDER BY slug")]

    # --- Virtual file generation ---

    def _read_virtual_file(self, parsed: dict) -> str | None:
        cur = self._conn.cursor()
        if parsed["type"] == "user":
            row = cur.execute(
                "SELECT * FROM users WHERE slug = ?", (parsed["slug"],)
            ).fetchone()
            if not row:
                return None
            return self._user_to_json(row)
        if parsed["type"] == "history":
            rows = cur.execute(
                "SELECT * FROM conversations WHERE user_slug = ? ORDER BY date",
                (parsed["slug"],),
            ).fetchall()
            if not rows:
                # Check if user exists
                user = cur.execute(
                    "SELECT slug FROM users WHERE slug = ?", (parsed["slug"],)
                ).fetchone()
                if not user:
                    return None
            return self._conversations_to_markdown(parsed["slug"], rows)
        return None

    def _get_modified_at(self, slug: str) -> str:
        cur = self._conn.cursor()
        row = cur.execute(
            "SELECT updated_at FROM users WHERE slug = ?", (slug,)
        ).fetchone()
        return row["updated_at"] if row else datetime.now(timezone.utc).isoformat()

    # --- BackendProtocol implementation ---

    def ls_info(self, path: str) -> list[FileInfo]:
        parsed = self._parse_path(path)
        if not parsed:
            return []
        if parsed["type"] == "root":
            return [
                FileInfo(path="/users", is_dir=True),
                FileInfo(path="/history", is_dir=True),
            ]
        if parsed["type"] == "dir":
            slugs = self._get_all_slugs()
            if parsed["dir"] == "users":
                return [
                    FileInfo(
                        path=f"/users/{s}.json",
                        is_dir=False,
                        modified_at=self._get_modified_at(s),
                    )
                    for s in slugs
                ]
            else:  # history
                return [
                    FileInfo(
                        path=f"/history/{s}.md",
                        is_dir=False,
                        modified_at=self._get_modified_at(s),
                    )
                    for s in slugs
                ]
        return []

    def read(self, file_path: str, offset: int = 0, limit: int = 2000) -> str:
        parsed = self._parse_path(file_path)
        if not parsed:
            return f"Error: invalid path '{file_path}'"
        if parsed["type"] in ("root", "dir"):
            return f"Error: '{file_path}' is a directory, not a file"
        content = self._read_virtual_file(parsed)
        if content is None:
            return f"Error: file not found '{file_path}'"
        lines = content.split("\n")
        selected = lines[offset : offset + limit]
        result = []
        for i, line in enumerate(selected, start=offset + 1):
            result.append(f"     {i}\t{line}")
        return "\n".join(result)

    def grep_raw(
        self, pattern: str, path: str | None = None, glob: str | None = None
    ) -> list[GrepMatch] | str:
        matches: list[GrepMatch] = []
        all_files = self._get_all_virtual_files()
        for fpath, content in all_files.items():
            if glob and not fnmatch(fpath, glob):
                continue
            if path and not fpath.startswith(path):
                continue
            for i, line in enumerate(content.split("\n"), start=1):
                if pattern in line:
                    matches.append(GrepMatch(path=fpath, line=i, text=line))
        return matches

    def glob_info(self, pattern: str, path: str = "/") -> list[FileInfo]:
        all_files = self._get_all_virtual_files()
        results: list[FileInfo] = []
        for fpath in all_files:
            if not fpath.startswith(path):
                continue
            if fnmatch(fpath, pattern):
                results.append(FileInfo(path=fpath, is_dir=False))
        # Also check directories
        for d in ("/users", "/history"):
            if d.startswith(path) and fnmatch(d, pattern):
                results.append(FileInfo(path=d, is_dir=True))
        return results

    def write(self, file_path: str, content: str) -> WriteResult:
        return WriteResult(error="SQLiteBackend is read-only for direct file writes")

    def edit(
        self,
        file_path: str,
        old_string: str,
        new_string: str,
        replace_all: bool = False,
    ) -> EditResult:
        return EditResult(error="SQLiteBackend is read-only for direct file edits")

    def upload_files(
        self, files: list[tuple[str, bytes]]
    ) -> list[FileUploadResponse]:
        return [
            FileUploadResponse(path=p, error="permission_denied") for p, _ in files
        ]

    def download_files(self, paths: list[str]) -> list[FileDownloadResponse]:
        results = []
        for fpath in paths:
            parsed = self._parse_path(fpath)
            if not parsed or parsed["type"] in ("root", "dir"):
                results.append(
                    FileDownloadResponse(path=fpath, error="file_not_found")
                )
                continue
            content = self._read_virtual_file(parsed)
            if content is None:
                results.append(
                    FileDownloadResponse(path=fpath, error="file_not_found")
                )
            else:
                results.append(
                    FileDownloadResponse(path=fpath, content=content.encode("utf-8"))
                )
        return results

    # --- Helpers ---

    def _get_all_virtual_files(self) -> dict[str, str]:
        """Generate all virtual files as {path: content}."""
        files: dict[str, str] = {}
        slugs = self._get_all_slugs()
        for slug in slugs:
            user_content = self._read_virtual_file({"type": "user", "slug": slug})
            if user_content:
                files[f"/users/{slug}.json"] = user_content
            history_content = self._read_virtual_file({"type": "history", "slug": slug})
            if history_content:
                files[f"/history/{slug}.md"] = history_content
        return files
