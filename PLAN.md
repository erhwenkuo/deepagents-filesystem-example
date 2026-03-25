# Refactor Plan: Deep Agents Virtual Filesystem Example (TypeScript -> Python)

## Overview

將原始 TypeScript 專案 [christian-bromann/deepagents-filesystem-example](https://github.com/christian-bromann/deepagents-filesystem-example) 重構為 Python 實作，使用 [langchain-ai/deepagents](https://github.com/langchain-ai/deepagents) Python 套件。

## 原始專案架構分析

原始專案展示了一個 AI Sales Assistant Agent，透過 CompositeBackend 整合三種儲存後端：

| 路徑前綴 | 後端 | 用途 |
|---------|------|------|
| `/docs/` | S3Backend | 公司文件（產品、定價、合規） |
| `/memories/` | SQLiteBackend (自訂) | 客戶資料與對話歷史 |
| `/workspace/` | FilesystemBackend | Agent 輸出檔案 |

核心元件：
- `index.ts` - Agent 主程式，設定 CompositeBackend 路由與系統提示
- `backends/sqlite-backend.ts` - 自訂後端，將 SQLite 資料庫映射為虛擬檔案系統
- `backends/s3-backend.ts` - S3 物件儲存後端
- `seed.ts` - 種子資料初始化（5 位客戶、S3 文件）

## Python deepagents 套件對應分析

Python `deepagents` 套件已內建以下後端：

| 原始 (TS) | Python deepagents 對應 | 備註 |
|-----------|----------------------|------|
| `CompositeBackend` | `deepagents.backends.CompositeBackend` | 直接可用 |
| `FilesystemBackend` | `deepagents.backends.FilesystemBackend` | 直接可用 |
| `StateBackend` | `deepagents.backends.StateBackend` | 直接可用（預設後端） |
| `S3Backend` | 無內建 | 需自訂實作 `BackendProtocol` |
| `SQLiteBackend` | 無內建 | 需自訂實作 `BackendProtocol` |
| `createDeepAgent` | `deepagents.create_deep_agent` | 直接可用 |
| `FilesystemMiddleware` | `deepagents.FilesystemMiddleware` | 提供 ls/read/write/edit/glob/grep 工具 |

## 實作計劃

### Phase 1: 專案基礎設定 ---- DONE

- [x] **1.1** 設定 `pyproject.toml` 依賴項：deepagents, langchain-anthropic, langgraph, boto3, python-dotenv
- [x] **1.2** 使用 `uv sync` 安裝 58 個套件到 `.venv`
- [x] **1.3** 建立 `.env.example` 環境變數模板
- [x] **1.4** 建立專案目錄結構（backends/, s3/, data/, workspace/）

### Phase 2: 自訂後端實作 ---- DONE

- [x] **2.1** 實作 `backends/sqlite_backend.py`
  - 實作 `BackendProtocol` 介面（ls_info, read, grep_raw, glob_info, download_files 等）
  - 虛擬路徑映射：`/users/{slug}.json`、`/history/{slug}.md`
  - 資料庫 Schema：users 表、conversations 表
  - 唯讀後端，write/edit 回傳錯誤
  - 提供 `upsert_user()`、`add_conversation()`、`clear()` 方法供 seed 使用

- [x] **2.2** 實作 `backends/s3_backend.py`
  - 實作 `BackendProtocol` 介面
  - 使用 `boto3` 進行 S3 操作，支援 S3 相容端點
  - 路徑轉換：虛擬路徑 <-> S3 key（含 prefix 支援）
  - 完整讀寫支援 + `delete()` 和 `write_force()` 供 seed 使用

### Phase 3: 種子資料 ---- DONE

- [x] **3.1** 建立 `s3/` 目錄下的公司文件（10 個 Markdown 檔案）
  - `acme-corp/` - company-info.md, pricing.md, integrations.md
  - `nexus-health/` - company-info.md, pricing.md, compliance.md
  - `greenleaf-analytics/` - company-info.md, pricing.md
  - `edutech-pro/` - company-info.md, pricing.md

- [x] **3.2** 實作 `seed.py`
  - 5 位客戶種子資料（共 21 筆對話記錄）
  - S3 上傳：遞迴讀取 `s3/` 目錄，delete + write_force 支援重複執行
  - SQLite 寫入：clear + upsert_user + add_conversation
  - SQLite 種子驗證通過

### Phase 4: 主程式 ---- DONE

- [x] **4.1** 實作 `main.py`
  - 使用 `BackendFactory` 模式建立 `CompositeBackend` 路由：
    - `/workspace/` -> `FilesystemBackend` (本地磁碟)
    - `/memories/` -> `SQLiteBackend` (自訂後端)
    - `/docs/` -> `S3Backend` (自訂後端)
    - default -> `StateBackend` (暫存空間，需 `ToolRuntime`)
  - 設定系統提示詞（Sales Assistant 角色，描述三個資料來源）
  - 使用 `create_deep_agent()` 建立 Agent（回傳 `CompiledStateGraph`）
  - Agent 自動整合 `FilesystemMiddleware`（ls, read_file, write_file, edit_file, glob, grep）
  - 使用 `MemorySaver` 作為 checkpointer
  - Agent 建立驗證通過（dry run，無需 API 呼叫）

### Phase 5: 測試與文件 ---- DONE

- [x] **5.1** 測試 seed 流程
  - SQLite seed: 5 users, 21 conversations 寫入成功
  - SQLiteBackend 全面測試通過：ls_info, read, grep_raw, glob_info, download_files, write/edit 唯讀驗證
  - S3Backend 透過 mock boto3 全面測試通過：ls_info, read, write, edit, delete, write_force, grep_raw, glob_info, upload_files, download_files
- [x] **5.2** 測試 Agent 執行流程
  - Agent 建立為 `CompiledStateGraph`（6 nodes, 7 edges）
  - CompositeBackend factory 正確建立，含三個路由後端
  - 完整 dry run 驗證通過（無需實際 API 呼叫）
  - 實際執行需設定 `.env` 中的 API keys
- [x] **5.3** 更新 README.md
  - 完整使用說明、架構圖、專案結構、環境變數文件

## 技術決策

1. **S3 客戶端**: 使用 `boto3` 而非 `aiobotocore`，保持同步操作簡潔性
2. **SQLite**: 使用 Python 標準庫 `sqlite3`，無需額外依賴
3. **環境管理**: 使用 `uv` + `.venv`，符合現代 Python 最佳實踐
4. **Model**: 使用 `langchain-anthropic` 的 `ChatAnthropic` 搭配 Claude
5. **BackendFactory 模式**: `StateBackend` 需要 `ToolRuntime`（由框架在初始化時注入），因此 `CompositeBackend` 必須透過工廠函式延遲建立，而非直接實例化
