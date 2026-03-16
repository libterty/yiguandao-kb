# Architecture

**Analysis Date:** 2026-03-16

## Pattern Overview

**Overall:** Five-phase RAG (Retrieval-Augmented Generation) pipeline with security guardrails

**Key Characteristics:**
- Modular, phase-based separation of concerns (ingestion → RAG → fine-tuning → security → API)
- Hybrid search combining dense vector retrieval with sparse BM25 ranking
- Streaming response delivery via Server-Sent Events (SSE)
- Pluggable LLM backends (Ollama local, xAI Grok cloud, OpenAI)
- Multi-layer security with injection detection and content filtering

## Layers

**Phase 1 — Ingestion (`src/ingestion/`):**
- Purpose: Parse documents, chunk intelligently, compute embeddings, store in vector DB
- Location: `src/ingestion/`
- Contains: PDF/DOCX parser, semantic-aware chunker, embedding service
- Depends on: LangChain, pymilvus, tiktoken
- Used by: Document upload API, batch ingestion scripts

**Phase 2 — RAG Pipeline (`src/rag/`):**
- Purpose: Execute hybrid search and stream LLM-generated responses with memory
- Location: `src/rag/`
- Contains: Milvus retriever, hybrid search engine (Dense + BM25 + RRF), RAG orchestrator
- Depends on: LangChain memory, embeddings, LLM factory
- Used by: Chat router (`src/api/routers/chat.py`)

**Phase 3 — Fine-tuning Support (`src/finetuning/`):**
- Purpose: Domain glossary injection, query enhancement, QA dataset generation
- Location: `src/finetuning/`
- Contains: Glossary + alias map, prompt optimizer, QA generator
- Depends on: LangChain, LLM
- Used by: RAG pipeline (optional query enhancement), standalone scripts

**Phase 4 — Security (`src/security/`):**
- Purpose: Protect against injection attacks, filter prohibited content, anonymize PII
- Location: `src/security/`
- Contains: Injection detector (syntax patterns), content filter (keyword lists), unified guardrail
- Depends on: presidio library
- Used by: Chat endpoint (input/output validation)

**Phase 5 — API & Deployment (`src/api/`):**
- Purpose: FastAPI application, authentication, routing, health checks
- Location: `src/api/`
- Contains: Main app, auth utilities, Pydantic schemas, SQLAlchemy models, three routers
- Depends on: FastAPI, SQLAlchemy, Prometheus
- Used by: Docker container entrypoint

## Data Flow

**Document Ingestion Flow:**

1. User uploads PDF/DOCX via `POST /api/documents/upload`
2. `documents.py` router validates file type and size
3. Calls `IngestionPipeline.ingest_file()` → `src/ingestion/pipeline.py`
4. `DocumentParser.parse()` extracts text, metadata, content hash
5. `SmartChunker.chunk()` splits by semantic boundaries (章節/段落) with 512-token max and 64-token overlap
6. `EmbeddingService.embed_and_store()` computes vectors and writes to Milvus collection
7. Document metadata saved to PostgreSQL `documents` table
8. Response includes chunk count and embeddings stored

**Chat Query Flow:**

1. User submits question via `POST /api/chat/query` (requires JWT token)
2. `SecurityGuardrail.check_input()` validates for injection/prohibited content
3. If streaming: returns `StreamingResponse(text/event-stream)` via `event_stream()` generator
4. If sync: collects full response and returns `ChatResponse` JSON
5. In both cases:
   - Query embedding computed via `EmbeddingService.embed_query()`
   - `HybridSearchEngine.search()` performs:
     - Dense retrieval: `MilvusRetriever.search()` with top_k=20
     - Sparse ranking: BM25 over dense results
     - Fusion: Reciprocal Rank Fusion (RRF) to top_k=5
   - Context built from retrieved chunks
   - System prompt injected with context
   - LLM streams response token-by-token
   - `ConversationBufferWindowMemory` (window=10) tracks conversation history
   - Full response saved to memory for multi-turn context
6. Before returning, `SecurityGuardrail.sanitize_output()` filters LLM response
7. Source documents returned alongside answer

**State Management:**

- **Session State:** In-memory `ConversationBufferWindowMemory` per instance (10-turn window)
- **User Sessions:** PostgreSQL `chat_sessions` table tracks session_id + user_id
- **Vector Store:** Milvus collection `yiguandao_kb` persisted to MinIO
- **Document Metadata:** PostgreSQL `documents` table stores ingestion records

## Key Abstractions

**RAGPipeline (`src/rag/pipeline.py`):**
- Purpose: Orchestrates entire query-to-response lifecycle
- Examples: `query()` (async generator), `get_sources()` (returns scored chunks)
- Pattern: Dependency injection (retriever, embedder, LLM, optimizer) initialized in `__init__`

**HybridSearchEngine (`src/rag/hybrid_search.py`):**
- Purpose: Ranks candidates using both semantic and lexical signals
- Pattern: RRF formula: `1 / (60 + rank)` for each retrieval method, summed
- Handles Chinese tokenization with jieba or character-level fallback

**SecurityGuardrail (`src/security/guardrail.py`):**
- Purpose: Single validation gateway for input/output
- Pattern: Composition of `InjectionDetector` + `ContentFilter`
- Raises `SecurityError` on blocked content, returns cleaned text on warnings

**LLM Factory (`src/core/llm_factory.py`):**
- Purpose: Encapsulates multi-provider LLM and embedding selection
- Pattern: Environment-driven provider selection (ollama / grok / openai)
- Default models: `gemma3:12b` (LLM), `nomic-embed-text` (embedding, 768 dims)

## Entry Points

**Application Entry (`src/api/main.py`):**
- Location: `src/api/main.py`
- Triggers: `docker compose up` or `uvicorn src.api.main:app`
- Responsibilities:
  - Initializes database tables via `create_tables()`
  - Mounts middleware (CORS, rate limiting, Prometheus)
  - Registers three routers (auth, chat, documents)
  - Serves frontend static files
  - Health check at `GET /health`

**Document Ingestion Script (`scripts/ingest_documents.py`):**
- Location: `scripts/ingest_documents.py`
- Triggers: `python3.11 scripts/ingest_documents.py --path data/raw/`
- Responsibilities: Batch ingestion loop, progress logging, error handling

**Authentication Router (`src/api/routers/auth.py`):**
- Location: `src/api/routers/auth.py`
- Routes: `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/refresh`
- Responsibilities: User registration, JWT token generation, token refresh

**Chat Router (`src/api/routers/chat.py`):**
- Location: `src/api/routers/chat.py`
- Routes: `POST /api/chat/query` (streaming), `POST /api/chat/query/sync` (non-streaming)
- Responsibilities: Orchestrates RAGPipeline, applies security checks, streams SSE

**Documents Router (`src/api/routers/documents.py`):**
- Location: `src/api/routers/documents.py`
- Routes: `POST /api/documents/upload`, `GET /api/documents/list`, `DELETE /api/documents/{id}`
- Responsibilities: File upload validation, pipeline invocation, metadata storage

## Error Handling

**Strategy:** Hierarchical exception handling with domain-specific custom exceptions

**Patterns:**

1. **SecurityError** (`src/security/guardrail.py`):
   - Raised when injection detected or content filtered
   - Caught in chat router, returns 400 HTTP error
   - Logged for audit trail

2. **Ingestion Exceptions** (`src/ingestion/`):
   - PDF parse errors: caught in `IngestionPipeline`, logged with document name
   - Milvus connection errors: caught, logged as collection not ready
   - Embedding failures: propagated, result in 500 API response

3. **API-Level Exceptions** (`src/api/main.py`):
   - Global exception handler catches unhandled exceptions
   - Returns generic 500 with Chinese error message
   - Logs full traceback via loguru

4. **Authentication Exceptions** (`src/api/auth.py`):
   - Invalid JWT raises `HTTPException(status_code=401)`
   - Insufficient role raises `HTTPException(status_code=403)`

## Cross-Cutting Concerns

**Logging:**
- Tool: loguru (colored, async-safe logging)
- Pattern: Structured logs with context (e.g., `[Phase 1]`, `[RAG]`, `[Guardrail]`)
- Levels: info (flow), success (completion), warning (security), exception (errors)

**Validation:**
- Input: Pydantic schemas (`ChatRequest`, `UserCreate`) with field constraints
- Boundary: Security guardrail validates all user inputs before processing
- Document upload: File extension whitelist + size limit (50 MB)

**Authentication:**
- Method: JWT tokens with RS256 signing via python-jose
- Dependency injection: `get_current_user` dependency extracts and validates token
- Role-based: `require_role()` enforces access control

**Rate Limiting:**
- Tool: slowapi
- Configured globally on app: `Limiter(key_func=get_remote_address)`
- Applied to sensitive endpoints (chat, document upload)

**Observability:**
- Metrics: Prometheus via `prometheus-fastapi-instrumentator`
- Endpoint: `GET /metrics` exposes request counts, latencies
- Tracing: Session IDs logged in chat flow for multi-turn tracking

---

*Architecture analysis: 2026-03-16*
