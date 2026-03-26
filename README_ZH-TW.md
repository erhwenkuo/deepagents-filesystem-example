# Deep Agents 虛擬檔案系統範例 (Python)

此範例展示如何在 Deep Agents 中使用多種儲存後端，呈現虛擬檔案系統對 AI Agent 的強大能力。

## 概覽

Agent 扮演銷售助理角色，能夠：
- 從 **S3** 讀取公司文件
- 從 **SQLite** 存取客戶資料與對話歷史
- 將個人化提案生成到 **本地檔案系統**


這是一個由 [langchain 的 Deep Agents SDK](https://github.com/langchain-ai/deepagents) 驅動的 AI 銷售助理，透過統一的虛擬檔案系統讀取多種儲存後端的資料。

從 [christian-bromann/deepagents-filesystem-example](https://github.com/christian-bromann/deepagents-filesystem-example)（TypeScript）重構為 Python 版本。

詳細說明：[The Secret to Scalable AI Agents: Virtual Filesystems with Deep Agents](https://www.youtube.com/watch?v=5oI_G8WL6rU)

## 架構


```bash
┌─────────────────────────────────────────────────────────────┐
│                      Deep Agent                             │
│                  (AI Sales Assistant)                       │
└───────────────────────┬─────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────┐
│                   CompositeBackend                          │
│                    (Path Router)                            │
└───────────────────────┬─────────────────────────────────────┘
                        │
        ┌───────────────┼───────────────┐
        │               │               │
        ▼               ▼               ▼
┌───────────────┐ ┌───────────────┐ ┌───────────────┐
│ /docs/        │ │ /memories/    │ │ /workspace/   │
│               │ │               │ │               │
│ S3 Backend    │ │ SQLite        │ │ Filesystem    │
│               │ │ Backend       │ │ Backend       │
│               │ │               │ │               │
│ Company docs  │ │ User profiles │ │ Generated     │
│ Pricing info  │ │ Conv history  │ │ proposals     │
└───────────────┘ └───────────────┘ └───────────────┘
```

Agent 使用 **CompositeBackend** 根據路徑前綴將檔案系統操作路由到不同的專用後端：

| 路徑 | 後端 | 儲存 |
|------|------|------|
| `/docs/` | S3Backend | AWS S3 / S3 相容儲存（公司文件） |
| `/memories/` | SQLiteBackend | SQLite 資料庫（客戶資料與對話歷史） |
| `/workspace/` | FilesystemBackend | 本地檔案系統（Agent 輸出） |

Agent 擁有檔案系統工具（`ls`、`read_file`、`write_file`、`edit_file`、`glob`、`grep`），能夠無縫瀏覽這些資料來源以產生個人化銷售提案。

## 種子資料

### 公司文件（`./s3/`）

| 公司 | 檔案 |
|------|------|
| Acme Corp | company-info.md, pricing.md, integrations.md |
| Nexus Health | company-info.md, pricing.md, compliance.md |
| GreenLeaf Analytics | company-info.md, pricing.md |
| EduTech Pro | company-info.md, pricing.md |

### 客戶資料（SQLite 資料庫）

客戶資料儲存在**關聯式資料庫**中，包含 `users` 和 `conversations` 資料表。`SQLiteBackend` 從資料庫合成虛擬檔案系統：

| 客戶 | 職位 | 公司 | 產業 | 對話數 |
|------|------|------|------|--------|
| Sarah Chen | Engineering Manager | TechStartup Inc | SaaS | 4 |
| Marcus Johnson | CTO | City General Hospital | 醫療 | 4 |
| Elena Rodriguez | Sustainability Director | SustainableCo | 製造業 | 4 |
| David Kim | Director of Online Learning | West Coast CC | 教育 | 4 |
| Priya Sharma | VP of Engineering | FinTech Innovations | 金融 | 5 |

**虛擬檔案映射：**
- `/memories/users/{name}.json` → 從 `users` 資料表生成
- `/memories/history/{name}.md` → 從 `conversations` 資料表生成


## 前置需求

- Python 3.13+
- [uv](https://docs.astral.sh/uv/) 套件管理工具
- AWS S3 bucket（或 S3 相容儲存如 MinIO）
- Anthropic API 金鑰**或** OpenAI API 金鑰（或任何 OpenAI 相容端點）


## 環境變數

建立 `.env` 檔案：

```bash
ANTHROPIC_API_KEY=your-anthropic-key

# S3 設定
AWS_S3_ENDPOINT=https://s3.us-west-2.amazonaws.com
AWS_S3_BUCKET=your-bucket-name
AWS_ACCESS_KEY_ID=your-access-key
AWS_SECRET_ACCESS_KEY=your-secret-key
```

| 變數 | 說明 |
|------|------|
| `MODEL` | 模型規格，格式 `provider:model`（預設：`anthropic:claude-sonnet-4-6`） |
| `ANTHROPIC_API_KEY` | Anthropic API 金鑰（使用 `anthropic:` 模型時必填） |
| `OPENAI_API_KEY` | OpenAI API 金鑰（使用 `openai:` 模型時必填） |
| `OPENAI_BASE_URL` | 自訂 OpenAI 相容 API 的 Base URL（可選） |
| `AWS_S3_BUCKET` | S3 Bucket 名稱 |
| `AWS_S3_ENDPOINT` | S3 端點 URL（MinIO 使用 `http://localhost:9000`） |
| `AWS_ACCESS_KEY_ID` | AWS / MinIO Access Key |
| `AWS_SECRET_ACCESS_KEY` | AWS / MinIO Secret Key |
| `AWS_DEFAULT_REGION` | AWS 區域（預設：`us-west-2`） |
| `AWS_S3_FORCE_PATH_STYLE` | 設為 `true` 以使用 path-style 定址（MinIO 必須） |

### 支援的模型供應商

| 供應商 | MODEL 範例 | 需求 |
|--------|-----------|------|
| Anthropic | `anthropic:claude-sonnet-4-6` | `ANTHROPIC_API_KEY` |
| OpenAI | `openai:gpt-4o` | `OPENAI_API_KEY` |
| Ollama | `openai:llama3` | `OPENAI_API_KEY=ollama`、`OPENAI_BASE_URL=http://localhost:11434/v1` |
| vLLM | `openai:my-model` | `OPENAI_API_KEY`、`OPENAI_BASE_URL=http://localhost:8000/v1` |
| LiteLLM | `openai:my-model` | `OPENAI_API_KEY`、`OPENAI_BASE_URL=http://localhost:4000/v1` |


## 快速開始（使用 MinIO）

最簡單的方式是使用內建的 MinIO 設定：

```bash
# 1. 啟動 MinIO（S3 相容儲存）
docker compose up -d

# 2. 安裝依賴
uv sync
source .venv/bin/activate

# 3. 設定環境變數
cp .env.example .env
# 編輯 .env：填入你的 ANTHROPIC_API_KEY（MinIO 預設值已設定好）

# 4. 初始化資料並執行
python seed.py

# 5. 有兩種方法來運行此代理

# 5.1 簡單方法（只需運行一次，然後在 "workspace/" 資料夾中查看結果）
python main.py

# 5.2 透過 Agent 終端使用者介面（您可以互動式地提出更多問題）
python agent_cli.py
```

MinIO 管理介面可在 http://localhost:9001 存取（帳號：`minioadmin`／密碼：`minioadmin`）。

## 設定（AWS S3）

```bash
uv sync
source .venv/bin/activate

cp .env.example .env
# 編輯 .env：填入 API 金鑰和 AWS S3 設定
```

## 使用方式

```bash
# 1. 初始化種子資料（S3 + SQLite）
python seed.py

# 2. 執行 Agent（使用 .env 中的 MODEL，預設：anthropic:claude-sonnet-4-6）
python main.py

# 或在命令列指定模型：
MODEL=openai:gpt-4o python main.py

# 使用 OpenAI 相容端點（Ollama、vLLM、LiteLLM 等）：
MODEL=openai:llama3 OPENAI_BASE_URL=http://localhost:11434/v1 OPENAI_API_KEY=ollama python main.py
```

Agent 將會：
1. 探索 `/docs/` 和 `/memories/` 中的可用資料
2. 讀取客戶資料與對話歷史
3. 找到對應的公司文件
4. 產生個人化銷售提案
5. 將輸出寫入 `/workspace/`

## 專案結構

```
.
├── main.py                  # Agent 主程式入口
├── agent_cli.py             # Agent 主程式入口 (使用 terminal UI)
├── seed.py                  # 種子資料初始化腳本
├── backends/
│   ├── sqlite_backend.py    # SQLite -> 虛擬檔案系統後端
│   └── s3_backend.py        # S3 物件儲存後端
├── s3/                      # 種子資料：公司文件（上傳至 S3）
│   ├── acme-corp/
│   ├── nexus-health/
│   ├── greenleaf-analytics/
│   └── edutech-pro/
├── data/                    # SQLite 資料庫（由 seed.py 建立）
├── workspace/               # Agent 輸出目錄
├── docker-compose.yml       # MinIO（S3 相容）本地環境設定
├── pyproject.toml
├── .env.example
├── CLAUDE.md                # 專案架構詳細說明
└── PLAN.md                  # 重構實作計劃
```

## 自訂後端

兩個自訂後端皆實作 `deepagents` 的 `BackendProtocol` 介面：

- **SQLiteBackend** — 將 SQLite 資料表映射為虛擬檔案：`/users/{slug}.json` 和 `/history/{slug}.md`。對 Agent 為唯讀；資料透過 `seed.py` 寫入。
- **S3Backend** — 使用 `boto3` 對 S3 相容物件儲存進行完整讀寫操作。

## 自訂設定

### 新增公司

1. 在 `./s3/your-company/` 建立資料夾
2. 新增 Markdown 檔案（company-info.md、pricing.md 等）
3. 執行 `python seed.py`

### 新增客戶

在 `seed.py` 的 `USERS` 陣列中新增使用者物件：

```python
{
  "slug": "new-customer",
  "name": "New Customer",
  "email": "new@example.com",
  "role": "CTO",
  "company": "Example Corp",
  "industry": "Tech",
  "team_size": 20,
  "interests": ["automation"],
  "current_tools": ["GitHub"],
  "budget": "enterprise",
  "decision_timeline": "Q1 2025",
  "requirements": null,
  "conversations": [
    {
      "date": "2024-03-01",
      "title": "Initial Call",
      "notes": ["Discussed requirements", "Very interested"],
    },
  ],
}
```

然後執行 `python seed.py`。


## 授權

MIT
