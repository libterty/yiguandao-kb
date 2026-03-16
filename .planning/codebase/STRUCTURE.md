# Codebase Structure

**Analysis Date:** 2026-03-16

## Directory Layout

```
yiguandao-kb/
├── src/                        # Source code (Python package)
│   ├── __init__.py
│   ├── api/                    # Phase 5: FastAPI application
│   │   ├── main.py             # Entry point, middleware, router registration
│   │   ├── auth.py             # JWT utilities, token generation/validation
│   │   ├── models/
│   │   │   ├── database.py     # SQLAlchemy async session, User/ChatSession/ChatMessage/Document models
│   │   │   └── schemas.py      # Pydantic schemas (ChatRequest, ChatResponse, SourceDocument, etc.)
│   │   └── routers/
│   │       ├── auth.py         # POST /api/auth/{register,login,refresh}
│   │       ├── chat.py         # POST /api/chat/{query,query/sync} (streaming & non-streaming)
│   │       └── documents.py    # POST /api/documents/upload, GET /list, DELETE /{id}
│   ├── core/
│   │   └── llm_factory.py      # Multi-provider LLM & embedding factory
│   ├── ingestion/              # Phase 1: Document processing pipeline
│   │   ├── pdf_parser.py       # Extract text from PDF/DOCX → ParsedDocument
│   │   ├── chunker.py          # Semantic-aware smart chunking (512 tokens, 64 overlap)
│   │   ├── embedder.py         # Compute embeddings, store to Milvus
│   │   └── pipeline.py         # Orchestrator: parse → chunk → embed → store
│   ├── rag/                    # Phase 2: RAG core (retrieval + generation)
│   │   ├── retriever.py        # Milvus vector search interface
│   │   ├── hybrid_search.py    # Dense + BM25 + RRF fusion
│   │   └── pipeline.py         # RAG orchestrator, streaming, memory
│   ├── finetuning/             # Phase 3: Domain-specific enhancements
│   │   ├── glossary.py         # Yiguandao terminology + aliases
│   │   ├── prompt_optimizer.py # Query normalization & term injection
│   │   └── qa_generator.py     # Auto-generate QA pairs for LoRA training
│   └── security/               # Phase 4: Input/output validation
│       ├── injection_detector.py    # Detect prompt injection patterns
│       ├── content_filter.py        # Keyword-based content filtering
│       └── guardrail.py             # Unified security gateway
├── scripts/                    # Utility scripts
│   ├── ingest_documents.py     # Batch document ingestion with CLI
│   ├── create_sample_data.py   # Generate 4 sample DOCX files
│   ├── generate_qa_dataset.py  # Create QA dataset from documents
│   └── reset_knowledge_base.py # Clear Milvus/PostgreSQL (with --yes flag)
├── tests/
│   ├── unit/                   # Unit tests
│   │   ├── test_chunker.py
│   │   ├── test_content_filter.py
│   │   └── test_injection_detector.py
│   └── integration/            # Integration tests
│       └── test_api.py         # API endpoint tests
├── docker/
│   ├── Dockerfile              # Multi-stage Python 3.11 + Tesseract
│   ├── docker-compose.yml      # Full stack: app, postgres, milvus, etcd, minio, nginx
│   └── nginx.conf              # Reverse proxy config
├── frontend/
│   ├── index.html              # Single-page Web UI (Tailwind CSS)
│   ├── static/css/             # Custom CSS styles
│   └── static/js/              # Client-side JavaScript
├── data/
│   ├── raw/                    # Original PDF/DOCX files for ingestion
│   ├── processed/              # Generated artifacts (QA datasets, etc.)
│   └── embeddings/             # Local embedding cache (optional)
├── docs/
│   ├── architecture.md         # System architecture overview
│   └── rag-deep-dive.md        # Detailed RAG pipeline explanation
├── pyproject.toml              # Python project manifest (hatchling)
├── .env.example                # Environment variables template
└── README.md                   # Setup and deployment guide
```

## Directory Purposes

**src/api/**
- Purpose: FastAPI application server, HTTP routing, middleware setup
- Contains: Application entrypoint, authentication, request/response schemas, SQLAlchemy ORM models, three router modules
- Key files: `main.py` (entry), `models/database.py` (ORM), `routers/chat.py` (core endpoint)

**src/ingestion/**
- Purpose: Convert raw documents into indexed vector chunks
- Contains: PDF/DOCX parser, smart chunking logic, embedding computation, Milvus storage
- Key files: `pipeline.py` (orchestrator), `chunker.py` (semantic splitting)

**src/rag/**
- Purpose: Search and generation orchestration
- Contains: Milvus retriever, hybrid search combining dense + sparse, RAG pipeline with memory
- Key files: `pipeline.py` (main RAG flow), `hybrid_search.py` (RRF ranking)

**src/finetuning/**
- Purpose: Domain knowledge enhancement and model optimization support
- Contains: Yiguandao glossary, prompt optimization, QA dataset generation
- Key files: `glossary.py` (terminology injection), `prompt_optimizer.py` (query enhancement)

**src/security/**
- Purpose: Protect API from prompt injection and harmful content
- Contains: Injection pattern detector, keyword-based content filter, unified guardrail
- Key files: `guardrail.py` (main gate), `injection_detector.py` (syntax analysis)

**src/core/**
- Purpose: Pluggable backend configuration
- Contains: LLM factory for Ollama/Grok/OpenAI switching
- Key files: `llm_factory.py` (provider abstraction)

**scripts/**
- Purpose: Administrative and bulk operations
- Key scripts: `ingest_documents.py` (batch ingest), `reset_knowledge_base.py` (cleanup)

**docker/**
- Purpose: Containerized deployment configuration
- Contains: Python image with Tesseract, Docker Compose full-stack definition
- Key files: `docker-compose.yml` (service orchestration)

**tests/**
- Purpose: Unit and integration test suites
- Contains: Chunker, content filter, injection detector unit tests; API endpoint integration tests
- Key files: Tests use pytest + pytest-asyncio

## Key File Locations

**Entry Points:**
- `src/api/main.py`: FastAPI application initialization
- `scripts/ingest_documents.py`: Batch document ingestion
- `scripts/create_sample_data.py`: Generate sample Yiguandao texts

**Configuration:**
- `.env.example`: Environment variable template
- `pyproject.toml`: Python dependencies and build config
- `docker/docker-compose.yml`: Service definitions and network

**Core Logic:**
- `src/rag/pipeline.py`: Query-to-response orchestration
- `src/ingestion/pipeline.py`: Document processing orchestration
- `src/api/routers/chat.py`: WebSocket-like streaming endpoint

**Data Models:**
- `src/api/models/database.py`: SQLAlchemy ORM (User, ChatSession, Document)
- `src/api/models/schemas.py`: Pydantic request/response schemas

**Testing:**
- `tests/unit/test_chunker.py`: Chunking logic tests
- `tests/integration/test_api.py`: HTTP endpoint tests

## Naming Conventions

**Files:**
- Snake case: `pdf_parser.py`, `hybrid_search.py`, `content_filter.py`
- Routers: `{entity}.py` in `routers/` (auth.py, chat.py, documents.py)
- Models: `database.py` (ORM), `schemas.py` (Pydantic)

**Directories:**
- Feature-organized: `ingestion/`, `rag/`, `security/` match Phase structure
- Not type-organized: No separate `models/` or `services/` directories at top level

**Classes:**
- PascalCase: `DocumentParser`, `SmartChunker`, `RAGPipeline`, `MilvusRetriever`
- Exception classes end with "Error": `SecurityError`

**Functions:**
- Snake case: `ingest_file()`, `embed_query()`, `check_input()`
- Private methods start with underscore: `_build_context()`, `_extract_section()`

**Constants:**
- UPPER_SNAKE_CASE: `COLLECTION_NAME`, `DEFAULT_TOP_K`, `OUTPUT_FIELDS`

## Where to Add New Code

**New Chat Feature (e.g., response feedback):**
- Primary code: `src/api/routers/chat.py` (new endpoint method)
- Database model: Add field to `ChatMessage` in `src/api/models/database.py`
- Schema: Add field to `ChatResponse` in `src/api/models/schemas.py`
- Tests: `tests/integration/test_api.py` (new test case)

**New Search Strategy (e.g., semantic reranking):**
- Implementation: Create new file `src/rag/reranker.py`
- Integration: Import and call from `src/rag/pipeline.py` after hybrid search
- Tests: `tests/unit/test_reranker.py`

**New Document Type Support (e.g., HTML):**
- Implementation: Extend `DocumentParser` in `src/ingestion/pdf_parser.py` or create `src/ingestion/html_parser.py`
- Integration: Modify `IngestionPipeline.ingest_file()` to detect type and dispatch
- Frontend: Update file extension whitelist in `src/api/routers/documents.py`

**New Security Rule (e.g., jailbreak patterns):**
- Implementation: Add patterns to `src/security/injection_detector.py` or create `src/security/jailbreak_detector.py`
- Integration: Call from `SecurityGuardrail.check_input()` in `src/security/guardrail.py`
- Tests: `tests/unit/test_jailbreak_detector.py`

**Utilities (shared helpers):**
- Location: Create `src/utils.py` or `src/common/` directory if >3 utilities
- Examples: text normalization, validation helpers, logging utilities

## Special Directories

**data/raw/**
- Purpose: Stores original document files for ingestion
- Generated: No (user uploads or manually placed)
- Committed: No (in .gitignore, each user's documents)

**data/processed/**
- Purpose: Stores generated artifacts (QA datasets, embeddings cache)
- Generated: Yes (from `generate_qa_dataset.py` or embedding pipeline)
- Committed: No (regenerated on demand)

**frontend/static/**
- Purpose: CSS and JavaScript assets served by Nginx
- Generated: No (manually written or bundled)
- Committed: Yes

**docker/**
- Purpose: Container build and orchestration
- Generated: No (static config)
- Committed: Yes

**tests/**
- Purpose: Unit and integration test suites
- Generated: No (written by developers)
- Committed: Yes

**.planning/**
- Purpose: GSD codebase mapping and planning documents
- Generated: Yes (by mapper agents)
- Committed: Yes

---

*Structure analysis: 2026-03-16*
