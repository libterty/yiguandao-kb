# External Integrations

**Analysis Date:** 2026-03-16

## APIs & External Services

**LLM Providers:**
- Ollama - Local inference engine (default)
  - SDK/Client: langchain-ollama 0.2.3
  - Config: OLLAMA_BASE_URL env var (default: http://localhost:11434)
  - Models: Gemma3:12b, Gemma3:27b, Gemma2:9b (configurable)
  - Implementation: `src/core/llm_factory.py` → `_build_ollama_llm()`

- xAI Grok - Cloud-based LLM (OpenAI API compatible)
  - SDK/Client: langchain-openai 0.2.11 (using OpenAI-compat adapter)
  - Auth: GROK_API_KEY env var (required when LLM_PROVIDER=grok)
  - Base URL: https://api.x.ai/v1
  - Models: grok-beta, grok-2 (configurable)
  - Implementation: `src/core/llm_factory.py` → `_build_grok_llm()`

- OpenAI - Cloud LLM (fallback/legacy)
  - SDK/Client: langchain-openai 0.2.11
  - Auth: OPENAI_API_KEY env var
  - Models: gpt-4o (default)
  - Implementation: `src/core/llm_factory.py` → `_build_openai_llm()`

**Embedding Providers:**
- Ollama Embeddings
  - SDK/Client: langchain-ollama 0.2.3
  - Model: nomic-embed-text (768-dim, default)
  - Alternative: mxbai-embed-large (1024-dim), bge-m3 (1024-dim), bge-large-zh (1024-dim)
  - Base URL: Same as LLM provider's OLLAMA_BASE_URL
  - Implementation: `src/core/llm_factory.py` → `_build_ollama_embedder()`

- OpenAI Embeddings
  - SDK/Client: langchain-openai 0.2.11
  - Model: text-embedding-3-large (3072-dim, default)
  - Alternative: text-embedding-3-small (1536-dim), text-embedding-ada-002 (1536-dim)
  - Auth: OPENAI_API_KEY env var
  - Implementation: `src/core/llm_factory.py` → `_build_openai_embedder()`

## Data Storage

**Databases:**
- PostgreSQL 16 (Alpine)
  - Connection: DATABASE_URL env var (postgresql+asyncpg://yiguandao:secret@postgres:5432/yiguandao_kb)
  - Client: SQLAlchemy 2.0.36 async + asyncpg 0.30.0
  - ORM: SQLAlchemy 2.0 with async sessions
  - Docker service: `postgres:16-alpine`
  - Port: 5436 (mapped from 5432 internal)
  - Tables defined in: `src/api/models/database.py`
    - `users` - Authentication and role management
    - `chat_sessions` - Conversation sessions with user association
    - `chat_messages` - Chat history (role, content, timestamps)
    - `documents` - Document metadata (filename, hash, upload info)

**Vector Database:**
- Milvus 2.4.13 (Standalone mode)
  - Connection: MILVUS_HOST + MILVUS_PORT env vars (localhost:19530)
  - Client: pymilvus 2.4.9
  - Collection name: yiguandao_kb (configurable via MILVUS_COLLECTION)
  - Vector dimension: 768 (nomic-embed-text default, configurable via EMBEDDING_DIM)
  - Index type: IVF_FLAT with Inner Product (IP) metric
  - Implementation: `src/ingestion/embedder.py` (EmbeddingService class)
  - Fields: chunk_id (primary), doc_hash, source, section, content, token_count, embedding vector
  - Docker service: `milvusdb/milvus:v2.4.13`
  - Dependencies: etcd v3.5.14 (metadata), MinIO (object storage)
  - Port: 19530 (vector search), 9091 (health)

**File Storage:**
- Local filesystem only
  - Data directory: `data/` (mounted as volume in docker-compose)
  - Raw documents: `data/raw/` - Input PDFs/DOCXs before processing
  - No cloud storage integration detected

**Caching:**
- None detected - All queries hit live database/vector store

## Authentication & Identity

**Auth Provider:**
- Custom JWT-based authentication
  - Implementation: `src/api/auth.py`
  - Algorithm: HS256 (HMAC SHA256)
  - Signing key: SECRET_KEY env var (must be 32+ chars for security)
  - Token expiry: ACCESS_TOKEN_EXPIRE_MINUTES env var (default: 480 minutes/8 hours)
  - Password hashing: Bcrypt via passlib library
  - Flow: OAuth2PasswordRequestForm → JWT token
  - Token dependency: `oauth2_scheme` using FastAPI's OAuth2PasswordBearer

**User Roles:**
- viewer - Read-only access
- editor - Document upload/edit
- admin - Full system access

**Implementation Details:**
- User model: `src/api/models/database.py` → User class
- Token schema: `src/api/models/schemas.py` → Token, UserCreate
- Auth endpoints:
  - POST `/api/auth/token` - Login (generate JWT)
  - POST `/api/auth/register` - Register new user (if enabled)
- Dependencies: `src/api/auth.py` → `get_current_user()`, `require_role()`

## Monitoring & Observability

**Logging:**
- Framework: loguru 0.7.3
- Configuration: LOG_LEVEL env var (default: INFO)
- Output: Console and file (based on loguru defaults)
- Usage: Structured logging throughout codebase with context
- Example levels: logger.info(), logger.warning(), logger.exception()

**Metrics:**
- Framework: prometheus-fastapi-instrumentator 7.0.0
- Endpoint: `/metrics` (Prometheus format)
- Metrics exposed: Request latency, status codes, response sizes
- Implementation: `src/api/main.py` → Instrumentator().instrument(app).expose(app)

**Error Tracking:**
- Not detected - Errors logged via loguru, no external service

**Health Checks:**
- HTTP endpoint: `GET /health`
- Response: JSON with status and version
- Database: PostgreSQL health check via `pg_isready` (docker-compose)
- Docker: Service dependencies with health conditions

## Rate Limiting

**Framework:** slowapi 0.1.9
- Implementation: `src/api/main.py`
- Key function: Remote IP address (`get_remote_address`)
- Global rate limiter: FastAPI state limiter
- Exception handler: Custom RateLimitExceeded response

## CI/CD & Deployment

**Hosting:**
- Docker Compose (local/self-hosted)
- Container orchestration: docker-compose.yml
- No cloud platform detected (AWS, GCP, Azure)

**Reverse Proxy:**
- Nginx (Alpine)
- Config: `docker/nginx.conf`
- Ports: 80 (HTTP)
- Features:
  - Upstream proxy to FastAPI (app:8000)
  - Security headers: X-Frame-Options, X-Content-Type-Options, X-XSS-Protection
  - Client body size limit: 60MB
  - SSE streaming optimization for /api/chat/query (buffering disabled)
  - Request timeout: 120s (general), 300s (chat queries)

**CI/CD Pipeline:**
- Not detected - No GitHub Actions, GitLab CI, or Jenkins config found

## Build & Deployment

**Docker Setup:**
- Base image: python:3.11-slim
- Build method: Hatchling (pyproject.toml)
- Install command: `pip install -e ".[dev]"`
- Service orchestration: 6 containers
  - app (FastAPI)
  - postgres (PostgreSQL 16)
  - milvus-standalone (Vector DB)
  - etcd (Milvus metadata store)
  - minio (Milvus object storage)
  - nginx (Reverse proxy)

## Environment Configuration

**Required env vars at startup:**
- `SECRET_KEY` - JWT signing key (32+ chars recommended)
- `GROK_API_KEY` - Required if LLM_PROVIDER=grok
- `OPENAI_API_KEY` - Required if LLM_PROVIDER=openai or EMBEDDING_PROVIDER=openai

**Optional env vars with defaults:**
- `LLM_PROVIDER` - (default: ollama)
- `LLM_MODEL` - (default: gemma3:12b)
- `EMBEDDING_PROVIDER` - (default: mirrors LLM_PROVIDER)
- `EMBEDDING_MODEL` - (default: nomic-embed-text for ollama, text-embedding-3-large for openai)
- `EMBEDDING_DIM` - (auto-inferred from model if not set)
- `OLLAMA_BASE_URL` - (default: http://localhost:11434)
- `MILVUS_HOST` - (default: localhost)
- `MILVUS_PORT` - (default: 19530)
- `MILVUS_COLLECTION` - (default: yiguandao_kb)
- `DATABASE_URL` - (default: postgresql+asyncpg://yiguandao:secret@localhost:5432/yiguandao_kb)
- `ACCESS_TOKEN_EXPIRE_MINUTES` - (default: 480)
- `APP_ENV` - (default: development)
- `CORS_ORIGINS` - (default: http://localhost:3000)
- `LOG_LEVEL` - (default: INFO)

**Secrets location:**
- Environment variables (via `.env` file or Docker secrets)
- File not committed to git (`.env` in `.gitignore`)

## Document Processing

**PDF Processing:**
- Primary: pdfplumber 0.11.4 (table-aware extraction)
- Secondary: PyPDF 5.1.0 (structure parsing)
- Fallback: pytesseract 0.3.13 (OCR for scanned PDFs)
- Implementation: `src/ingestion/pdf_parser.py` → DocumentParser class

**DOCX Processing:**
- Library: python-docx 1.1.2
- Implementation: `src/ingestion/pdf_parser.py` → DocumentParser class

**Generic Document Processing:**
- Library: Unstructured 0.16.x (multi-format support)
- Handles: PDF, DOCX, TXT, and more
- Implementation: `src/ingestion/pdf_parser.py` → partition() function

**OCR Support:**
- Engine: Tesseract
- Language packs: Traditional Chinese (chi-tra), Simplified Chinese (chi-sim)
- Trigger: When PDF extraction fails or confidence is low
- Library: pytesseract 0.3.13

## Webhooks & Callbacks

**Incoming:**
- Not detected - No webhook endpoints for external events

**Outgoing:**
- Not detected - No external webhook notifications

## Security Integration

**PII Detection & Anonymization:**
- Framework: Presidio 2.2.355 (analyzer + anonymizer)
- Implementation: `src/security/` module
- Usage: Content filtering before storage/response
- Capabilities: PII detection and removal in documents and responses

**CORS:**
- Framework: FastAPI CORSMiddleware
- Allowed origins: CORS_ORIGINS env var (default: http://localhost:3000)
- Allowed methods: GET, POST, DELETE
- Allowed headers: *
- Implementation: `src/api/main.py`

**Security Headers (Nginx):**
- X-Frame-Options: SAMEORIGIN
- X-Content-Type-Options: nosniff
- X-XSS-Protection: 1; mode=block

---

*Integration audit: 2026-03-16*
