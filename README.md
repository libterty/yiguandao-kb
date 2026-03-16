# 道輝 — 一貫道內部知識庫系統

基於 RAG 架構的一貫道典籍智慧問答系統，支援 PDF 解析、混合搜索、安全防護與 Web 介面。
預設使用本機 **Ollama + Gemma3:12b**，無需雲端 API 金鑰即可運行。

---

## 前置需求

- [Ollama](https://ollama.com) 已安裝並執行
- Docker + Docker Compose
- Python 3.11+

---

## Step 1 — 安裝 Ollama 並拉取模型

```bash
# macOS
brew install ollama

# Linux
curl -fsSL https://ollama.com/install.sh | sh

# 啟動 Ollama 服務（背景執行）
ollama serve &

# 拉取 LLM：Gemma3 12B（約 8 GB）
ollama pull gemma3:12b

# 拉取 Embedding 模型：nomic-embed-text（約 274 MB）
ollama pull nomic-embed-text

# 確認模型已就緒
ollama list
```

> **記憶體建議**：gemma3:12b 需約 10 GB RAM（或 VRAM）。
> 記憶體不足可改用較輕量的 `gemma3:4b`（約 4 GB）或 `gemma2:2b`（約 2 GB），
> 只需在 `.env` 中調整 `LLM_MODEL`。

---

## Step 2 — 設定環境變數

```bash
cp .env.example .env
```

`.env` 預設值即為 Ollama + Gemma3:12b，通常不需更動：

```dotenv
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434
LLM_MODEL=gemma3:12b

EMBEDDING_PROVIDER=ollama
EMBEDDING_MODEL=nomic-embed-text
```

---

## Step 3 — 啟動所有服務

```bash
cd docker
docker compose up -d
```

啟動的容器：

| 容器 | 用途 | Port |
|------|------|------|
| `app` | FastAPI 應用 | 8000 |
| `postgres` | 對話紀錄 / metadata | 5436 |
| `milvus-standalone` | 向量資料庫 | 19530 |
| `etcd` / `minio` | Milvus 依賴 | — |
| `nginx` | 反向代理 | 80 |

確認服務健康：

```bash
docker compose ps
curl http://localhost/health
```

---

## Step 4 — 匯入典籍文件

```bash
python3.11 -m venv venv
source venv/bin/activate
pip install -e ".[dev]"

# 先生成範例典籍（4 份 DOCX，含教義、十條大願、修行方法、道場規範）
python3.11 scripts/create_sample_data.py

# 批次匯入 data/raw/ 下所有文件
python3.11 scripts/ingest_documents.py --path data/raw/

# 或匯入單一檔案
python3.11 scripts/ingest_documents.py --file data/raw/典籍.pdf
```

範例典籍說明：

| 檔案 | 內容 |
|------|------|
| `基礎教義總覽.docx` | 天道概說、三寶要義、求道儀式、五教同源 |
| `十條大願詳解.docx` | 十條大願逐條說明與修行意義 |
| `修行方法指引.docx` | 日課功課、清口素食、五常實踐、三省吾身 |
| `道場規範手冊.docx` | 佛堂禮儀、道場活動規範、壇主職責 |

---

## Step 5 — 開啟 Web 介面

```
open http://localhost
```

預設帳號請先透過 API 建立：

```bash
curl -X POST http://localhost/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "YourPassword123", "role": "admin"}'
```

---

## 切換至 xAI Grok

如需使用雲端 Grok，修改 `.env`：

```dotenv
LLM_PROVIDER=grok
LLM_MODEL=grok-beta
GROK_API_KEY=xai-...

# Embedding 仍可維持本機 Ollama
EMBEDDING_PROVIDER=ollama
EMBEDDING_MODEL=nomic-embed-text
```

---

## 架構

```
Phase 1 — Data Ingestion
  PDF/DOCX → DocumentParser → SmartChunker → EmbeddingService (Ollama) → Milvus

Phase 2 — RAG Pipeline
  Query → HybridSearch (Vector + BM25 + RRF) → Gemma3:12b (Ollama) → Response

Phase 3 — Fine-tuning Strategy
  Glossary Injection + QADatasetGenerator → LoRA Fine-tuning (預留接口)

Phase 4 — Security
  SecurityGuardrail → InjectionDetector + ContentFilter → PII Anonymizer

Phase 5 — Deployment
  FastAPI + PostgreSQL + Milvus + Nginx → Docker Compose
```

## Tech Stack

| 層級 | 技術 |
|------|------|
| API | FastAPI + Python 3.11 |
| RAG | LangChain + LlamaIndex |
| LLM | Ollama Gemma3:12b（本機）/ xAI Grok（可選）|
| Embedding | Ollama nomic-embed-text（本機）|
| Vector DB | Milvus 2.4 |
| Relational DB | PostgreSQL 16（port 5436）|
| Frontend | HTML + Tailwind CSS |
| Container | Docker Compose |

## API 文件

啟動後訪問 `http://localhost:8000/docs`

## 清空已匯入的典籍

```bash
# 互動確認模式（會提示確認）
python3.11 scripts/reset_knowledge_base.py

# 靜默模式（直接執行，適合 CI）
python3.11 scripts/reset_knowledge_base.py --yes

# 只清向量資料庫（Milvus），保留 PostgreSQL 文件紀錄
python3.11 scripts/reset_knowledge_base.py --vectors-only

# 同時清空對話紀錄
python3.11 scripts/reset_knowledge_base.py --yes --include-chat-history
```

清空後重新匯入：

```bash
python3.11 scripts/ingest_documents.py --path data/raw/
```

> **注意**：更換 Embedding 模型（例如從 `nomic-embed-text` 換成 `mxbai-embed-large`）時，
> 因向量維度不同，**必須先清空再重新匯入**，否則 Milvus 會報維度錯誤。

---

## 生成 QA 資料集

```bash
python3.11 scripts/generate_qa_dataset.py \
  --file data/raw/典籍.pdf \
  --output data/processed/qa_dataset.json \
  --pairs-per-chunk 5
```
