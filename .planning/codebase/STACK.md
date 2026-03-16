# Technology Stack

**Analysis Date:** 2026-03-16

## Languages

**Primary:**
- Python 3.11+ - All backend code, document processing, RAG pipeline, API server

**Secondary:**
- JavaScript/TypeScript (frontend) - Web UI served from `frontend/` directory

## Runtime

**Environment:**
- Python 3.11+ (slim Docker image: `python:3.11-slim`)

**Package Manager:**
- pip via hatchling build system
- Lockfile: `pyproject.toml` (non-standard, no lock file detected)

## Frameworks

**Core:**
- FastAPI 0.115.5 - REST API, WebSocket support, automatic docs
- Uvicorn 0.32.1 - ASGI server with standard extras
- Pydantic 2.10.3 - Data validation, schema definition

**LLM & RAG:**
- LangChain 0.3.10 - LLM orchestration, embedding abstractions
- LangChain Ollama 0.2.3 - Ollama integration (ChatOllama, OllamaEmbeddings)
- LangChain OpenAI 0.2.11 - OpenAI/Grok API compatibility
- LangChain Community 0.3.10 - Community integrations
- LLaMA-Index 0.12.x - RAG pipeline framework
- OpenAI SDK 1.57.0 - Grok's OpenAI-compatible client

**Vector Search:**
- PyMilvus 2.4.9 - Vector database client
- Llama-Index Milvus 0.3.x - Integration with vector store
- Sentence Transformers 3.3.1 - Embedding models
- Rank BM25 0.2.2 - Hybrid search (sparse retrieval)

**Document Processing:**
- PyPDF 5.1.0 - PDF parsing
- pdfplumber 0.11.4 - PDF table/content extraction
- Unstructured 0.16.x - Multi-format document parsing (PDF, DOCX)
- python-docx 1.1.2 - DOCX parsing and generation
- pytesseract 0.3.13 - OCR (Chinese support via tesseract-ocr-chi-tra/sim)
- Pillow 11.0.0 - Image processing for OCR

**Database:**
- SQLAlchemy 2.0.36 - ORM with async support
- asyncpg 0.30.0 - PostgreSQL async driver
- Alembic 1.14.0 - Database migrations
- psycopg2-binary 2.9.10 - PostgreSQL driver (fallback)

**Security:**
- Presidio 2.2.355 - PII detection (analyzer + anonymizer)
- python-jose 3.3.0 - JWT token creation/verification
- passlib 1.7.4 - Password hashing (bcrypt)
- bcrypt 3.2+ - Cryptographic hashing
- slowapi 0.1.9 - Rate limiting

**Observability:**
- loguru 0.7.3 - Structured logging
- prometheus-fastapi-instrumentator 7.0.0 - Metrics exposure

**Utilities:**
- python-dotenv 1.0.1 - Environment variable loading
- tiktoken 0.8.0 - Token counting for embeddings
- python-multipart 0.0.12 - Multipart form parsing

## Testing

**Framework:**
- pytest 8.3.4 - Test runner
- pytest-asyncio 0.24.0 - Async test support
- httpx 0.28.1 - HTTP client for testing

**Test Configuration:**
- Config file: `pyproject.toml` → `[tool.pytest.ini_options]`
- Asyncio mode: auto
- Test paths: `tests/` directory

## Configuration

**Environment:**
- `.env.example` - Example configuration template (non-sensitive)
- `.env` - Runtime configuration (not committed, contains defaults)
- Environment variables control:
  - LLM provider (ollama | grok | openai)
  - Embedding provider and model
  - Database connections (PostgreSQL, Milvus)
  - Security tokens (SECRET_KEY, JWT expiry)
  - CORS origins
  - Logging level

**Key Environment Variables:**
- `LLM_PROVIDER` - Provider selection (default: ollama)
- `LLM_MODEL` - Model name (default: gemma3:12b)
- `EMBEDDING_PROVIDER` - Embedding provider (default: ollama)
- `EMBEDDING_MODEL` - Embedding model (default: nomic-embed-text)
- `EMBEDDING_DIM` - Vector dimension (auto-inferred if not set)
- `OLLAMA_BASE_URL` - Ollama endpoint (default: http://localhost:11434)
- `GROK_API_KEY` - xAI Grok API key (required if LLM_PROVIDER=grok)
- `MILVUS_HOST` - Vector DB host (default: localhost)
- `MILVUS_PORT` - Vector DB port (default: 19530)
- `MILVUS_COLLECTION` - Vector collection name (default: yiguandao_kb)
- `DATABASE_URL` - PostgreSQL async connection string
- `SECRET_KEY` - JWT signing key (must be set to 32+ chars)
- `ACCESS_TOKEN_EXPIRE_MINUTES` - JWT token TTL (default: 480 minutes)
- `APP_ENV` - Deployment environment (development | production)
- `CORS_ORIGINS` - Comma-separated CORS allowed origins
- `LOG_LEVEL` - Logging verbosity (default: INFO)

**Build:**
- `docker/Dockerfile` - Multi-layer build for Python 3.11
- `docker/docker-compose.yml` - Orchestration of all services
- `docker/nginx.conf` - Reverse proxy configuration

## System Dependencies

**Docker Image (python:3.11-slim):**
- tesseract-ocr - OCR engine
- tesseract-ocr-chi-tra - Traditional Chinese OCR language pack
- tesseract-ocr-chi-sim - Simplified Chinese OCR language pack
- libpq-dev - PostgreSQL client libraries
- gcc - C compiler for packages requiring native compilation

## Platform Requirements

**Development:**
- Python 3.11+
- Ollama (for local LLM/embedding models)
- Docker and Docker Compose
- PostgreSQL 16+ (via Docker)
- Milvus 2.4.13+ (via Docker)

**Production:**
- Docker Compose orchestration
- PostgreSQL 16 (Alpine)
- Milvus standalone mode with etcd and MinIO backends
- Nginx as reverse proxy
- Minimum 10GB RAM for gemma3:12b model (or use smaller models)

---

*Stack analysis: 2026-03-16*
