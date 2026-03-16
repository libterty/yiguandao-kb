# 道輝 — 系統架構總覽

> 一貫道內部知識庫系統（yiguandao-kb）
> 基於 RAG 架構，支援本機 Ollama 或雲端 xAI Grok

---

## Tech Stack

| 層級 | 技術 | 說明 |
|------|------|------|
| API | FastAPI + Python 3.11 | 非同步 Web 框架 |
| RAG | LangChain + pymilvus | 檢索增強生成框架 |
| LLM | Ollama Gemma3:12b / xAI Grok | 語言模型，可切換 |
| Embedding | Ollama nomic-embed-text（768 維）| 向量化模型 |
| Vector DB | Milvus 2.4 | 向量儲存與 ANN 搜索 |
| Relational DB | PostgreSQL 16 | 對話紀錄 / 文件 metadata |
| Frontend | HTML + Tailwind CSS | 單頁 Web 介面 |
| Container | Docker Compose | 全棧容器化部署 |

---

## 目錄結構

```
yiguandao-kb/
├── src/
│   ├── api/                     # Phase 5：FastAPI 應用
│   │   ├── main.py              # 入口：CORS、Rate Limiting、路由掛載、Prometheus
│   │   ├── auth.py              # JWT 工具函式（token 生成/驗證）
│   │   ├── models/
│   │   │   ├── database.py      # SQLAlchemy 非同步設定、create_tables()
│   │   │   └── schemas.py       # Pydantic schema：ChatRequest、ChatResponse、SourceDocument
│   │   └── routers/
│   │       ├── auth.py          # POST /api/auth/register, /login, /refresh
│   │       ├── chat.py          # POST /api/chat/query（SSE 串流）、/query/sync
│   │       └── documents.py     # POST /api/documents/ingest, GET /list, DELETE /{id}
│   ├── core/
│   │   └── llm_factory.py       # LLM / Embedding 工廠（Ollama / Grok / OpenAI 三選一）
│   ├── ingestion/               # Phase 1：文件匯入（詳見 ingestion.md）
│   │   ├── pdf_parser.py        # PDF / DOCX 解析 → ParsedDocument
│   │   ├── chunker.py           # 智慧分段 512 token，64 overlap
│   │   ├── embedder.py          # Embedding + 寫入 Milvus
│   │   └── pipeline.py          # 整合入口：parse → chunk → embed → store
│   ├── rag/                     # Phase 2：RAG 核心（詳見 rag-deep-dive.md）
│   │   ├── retriever.py         # Milvus 向量搜索（Inner Product）
│   │   ├── hybrid_search.py     # 混合搜索（Dense Vector + BM25 + RRF）
│   │   └── pipeline.py          # RAG 主流程（查詢強化 → 搜索 → 生成 → 記憶）
│   ├── finetuning/              # Phase 3：Fine-tuning 輔助
│   │   ├── glossary.py          # 一貫道領域詞彙表 + ALIAS_MAP
│   │   ├── prompt_optimizer.py  # 查詢詞正規化 + 術語定義注入
│   │   └── qa_generator.py      # 自動生成問答對（供 LoRA 微調使用）
│   └── security/                # Phase 4：安全防護
│       ├── injection_detector.py # Prompt Injection 偵測
│       ├── content_filter.py     # 違禁內容過濾
│       └── guardrail.py          # 統一安全閘道（check_input + sanitize_output）
├── scripts/
│   ├── ingest_documents.py      # 批次匯入文件
│   ├── create_sample_data.py    # 生成範例典籍（4 份 DOCX）
│   ├── generate_qa_dataset.py   # 生成 QA 微調資料集
│   └── reset_knowledge_base.py  # 清空知識庫（可選擇只清向量或同時清對話）
├── tests/
│   ├── unit/                    # 單元測試：chunker、content_filter、injection_detector
│   └── integration/             # 整合測試：API endpoints
├── docker/
│   ├── Dockerfile               # Python 3.11 多階段構建
│   ├── docker-compose.yml       # 全棧：app + postgres + milvus + etcd + minio + nginx
│   └── nginx.conf               # 反向代理：/ → 前端，/api → FastAPI
├── frontend/
│   └── index.html               # 單頁 Web 介面（Tailwind CSS）
└── data/
    ├── raw/                     # 原始典籍（PDF / DOCX）
    └── processed/               # QA 資料集等處理後產物
```

---

## 五個 Phase 概覽

| Phase | 模組 | 核心職責 |
|-------|------|---------|
| Phase 1 | `src/ingestion/` | PDF/DOCX → 分段 → 向量化 → Milvus |
| Phase 2 | `src/rag/` | 混合搜索 + LLM 生成（核心功能）|
| Phase 3 | `src/finetuning/` | 術語表 + 查詢強化 + QA 資料集生成 |
| Phase 4 | `src/security/` | Prompt Injection 防護 + 內容過濾 |
| Phase 5 | `src/api/` | FastAPI + JWT 認證 + SSE 串流輸出 |

**RAG 流程詳解請見 [rag-deep-dive.md](./rag-deep-dive.md)**

---

## 部署架構

```
Internet
    │
    ▼
[Nginx :80]
  /api/*  → [FastAPI :8000]
  /       → [前端靜態檔案]
               │
       ┌───────┴───────┐
       ▼               ▼
[PostgreSQL :5436]  [Milvus :19530]
  對話紀錄              向量資料庫
  文件 metadata           │
  使用者帳號         ┌────┴────┐
                    ▼         ▼
                 [etcd]    [MinIO]
               Milvus 元數據  Milvus 資料持久化
```

### 監控端點

| 端點 | 用途 |
|------|------|
| `GET /health` | 健康檢查 |
| `GET /metrics` | Prometheus 指標 |
| `GET /docs` | Swagger API 文件（開發環境）|

---

## 環境變數

| 變數 | 預設值 | 說明 |
|------|--------|------|
| `LLM_PROVIDER` | `ollama` | `ollama` / `grok` / `openai` |
| `LLM_MODEL` | `gemma3:12b` | LLM 模型名稱 |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama 服務位址 |
| `GROK_API_KEY` | — | xAI API 金鑰（grok 模式必填）|
| `EMBEDDING_PROVIDER` | `ollama` | `ollama` / `openai` |
| `EMBEDDING_MODEL` | `nomic-embed-text` | Embedding 模型（決定向量維度）|
| `EMBEDDING_DIM` | 自動推斷 | 覆寫向量維度（換模型時使用）|
| `MILVUS_HOST` | `localhost` | Milvus 主機 |
| `MILVUS_PORT` | `19530` | Milvus 埠號 |
| `MILVUS_COLLECTION` | `yiguandao_kb` | Collection 名稱 |
| `DATABASE_URL` | `postgresql+asyncpg://...` | PostgreSQL 連線字串 |
| `SECRET_KEY` | — | JWT 簽名金鑰（**必填，請設定強密碼**）|
| `CORS_ORIGINS` | `http://localhost:3000` | 允許的前端來源 |
| `APP_ENV` | `development` | `production` 會關閉 /docs |

> 生成 SECRET_KEY：`python3 -c "import secrets; print(secrets.token_hex(32))"`

---

## 更換 Embedding 模型注意事項

不同模型的向量維度不同，更換後**必須清空 Milvus 再重新匯入**：

```bash
# 1. 清空向量資料庫
python3.11 scripts/reset_knowledge_base.py --vectors-only --yes

# 2. 修改 .env
EMBEDDING_MODEL=mxbai-embed-large   # 1024 維
# EMBEDDING_DIM=1024                # 若自動推斷失敗才需要

# 3. 重新匯入
python3.11 scripts/ingest_documents.py --path data/raw/
```

已知模型維度對照：

| 模型 | 維度 |
|------|------|
| `nomic-embed-text` | 768 |
| `mxbai-embed-large` | 1024 |
| `bge-m3` | 1024 |
| `bge-large-zh` | 1024 |
| `text-embedding-3-large` | 3072 |
