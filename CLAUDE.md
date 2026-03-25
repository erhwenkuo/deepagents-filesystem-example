# Deep Agents Virtual Filesystem Example (Python)

## 專案概述

使用 Python `deepagents` 套件實作的虛擬檔案系統範例，展示如何透過 CompositeBackend 整合多種儲存後端（S3、SQLite、Local Filesystem），建構一個 AI Sales Assistant Agent。

## 環境設定

```bash
# 啟動 MinIO（S3 相容儲存，可選）
docker compose up -d

# 安裝依賴並啟動 virtual environment
uv sync
source .venv/bin/activate

# 設定環境變數
cp .env.example .env
# 編輯 .env 填入 API keys（MinIO 預設值已填入）

# 初始化種子資料
python seed.py

# 執行 Agent
python main.py
```

## 專案結構

```
deepagents-filesystem-example/
├── CLAUDE.md                # 專案說明（本檔案）
├── PLAN.md                  # 重構計劃
├── pyproject.toml           # Python 專案設定與依賴
├── .python-version          # Python 版本
├── .env.example             # 環境變數模板
├── .gitignore               # Git 忽略規則
│
├── main.py                  # Agent 主程式入口
├── seed.py                  # 種子資料初始化腳本
│
├── backends/                # 自訂後端實作
│   ├── __init__.py
│   ├── sqlite_backend.py    # SQLite -> 虛擬檔案系統後端
│   └── s3_backend.py        # S3 物件儲存後端
│
├── s3/                      # S3 種子資料（公司文件）
│   ├── acme-corp/
│   │   ├── overview.md
│   │   ├── pricing.md
│   │   └── compliance.md
│   ├── nexus-health/
│   │   ├── overview.md
│   │   ├── pricing.md
│   │   └── compliance.md
│   ├── greenleaf-analytics/
│   │   ├── overview.md
│   │   ├── pricing.md
│   │   └── compliance.md
│   └── edutech-pro/
│       ├── overview.md
│       ├── pricing.md
│       └── compliance.md
│
├── data/                    # SQLite 資料庫（由 seed.py 建立）
│   └── memories.db
│
└── workspace/               # Agent 輸出目錄
```

## 架構設計

### CompositeBackend 路由

```
路徑前綴         後端                     儲存
─────────────────────────────────────────────────
/docs/          S3Backend               AWS S3 / S3 相容儲存
/memories/      SQLiteBackend           SQLite 資料庫（虛擬檔案）
/workspace/     FilesystemBackend       本地檔案系統
(default)       StateBackend            暫存（in-memory）
```

### 核心元件

#### `main.py`
- 透過 `MODEL` 環境變數選擇模型（支援 Anthropic / OpenAI / OpenAI-compatible）
- `create_model()` 根據 provider 前綴建立對應的 `BaseChatModel`
- 建立 `CompositeBackend`，將路徑前綴路由到不同後端
- 設定系統提示詞，引導 Agent 作為 Sales Assistant
- 使用 `create_deep_agent()` 搭配 `FilesystemMiddleware` 建立 Agent
- Agent 透過虛擬檔案系統工具（ls、read_file、write_file 等）操作資料

#### `backends/sqlite_backend.py`
- 實作 `BackendProtocol` 介面
- 將 SQLite 資料庫映射為虛擬檔案系統：
  - `/users/{slug}.json` -> users 表的 JSON 檔案
  - `/history/{slug}.md` -> conversations 表的 Markdown 檔案
- 資料庫 Schema:
  - `users`: slug, name, email, role, company, industry, team_size, interests, current_tools, budget, decision_timeline, requirements, created_at, updated_at
  - `conversations`: id, user_slug, date, title, notes, created_at

#### `backends/s3_backend.py`
- 實作 `BackendProtocol` 介面
- 使用 `boto3` 操作 S3 相容儲存
- 支援 S3 相容端點（MinIO、Cloudflare R2 等）

#### `seed.py`
- 上傳 `s3/` 目錄下的文件到 S3
- 建立 SQLite 資料庫並寫入 5 位客戶的資料與對話歷史

### 依賴套件

| 套件 | 用途 |
|------|------|
| `deepagents` | Agent 框架核心（create_deep_agent, CompositeBackend, FilesystemMiddleware） |
| `langchain-anthropic` | Anthropic Claude 模型整合 |
| `langchain-openai` | OpenAI / OpenAI-compatible 模型整合 |
| `langgraph` | Agent 執行引擎 |
| `boto3` | AWS S3 操作 |
| `python-dotenv` | .env 檔案載入 |

### 環境變數

| 變數 | 說明 |
|------|------|
| `MODEL` | 模型規格，格式 `provider:model-name`（預設 `anthropic:claude-sonnet-4-6`） |
| `ANTHROPIC_API_KEY` | Anthropic API 金鑰（使用 `anthropic:` 模型時必填） |
| `OPENAI_API_KEY` | OpenAI API 金鑰（使用 `openai:` 模型時必填） |
| `OPENAI_BASE_URL` | 自訂 OpenAI 相容端點 URL（可選，用於 Ollama/vLLM/LiteLLM） |
| `AWS_S3_BUCKET` | S3 Bucket 名稱（MinIO 預設 `deepagents`） |
| `AWS_S3_ENDPOINT` | S3 端點 URL（MinIO: `http://localhost:9000`） |
| `AWS_ACCESS_KEY_ID` | AWS / MinIO Access Key |
| `AWS_SECRET_ACCESS_KEY` | AWS / MinIO Secret Key |
| `AWS_DEFAULT_REGION` | AWS 區域（預設 us-west-2） |
| `AWS_S3_FORCE_PATH_STYLE` | 設為 `true` 使用 path-style 定址（MinIO 必須） |
