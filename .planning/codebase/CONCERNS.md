# Codebase Concerns

**Analysis Date:** 2026-03-16

## Tech Debt

### Global RAG Pipeline Singleton Pattern

**Issue:** RAG pipeline and ingestion pipeline are instantiated as module-level globals in routers
- Files: `src/api/routers/chat.py` (lines 17-26), `src/api/routers/documents.py` (lines 22-29)
- Impact: No dependency injection, difficult to test, memory leak risk if pipelines are re-created, makes multi-instance deployment problematic
- Fix approach: Implement a DI container or FastAPI dependency with lifecycle management, cache pipeline instances properly in app state

### Bare Exception Handlers

**Issue:** Multiple locations catch generic `Exception` without specific handling
- Files:
  - `src/ingestion/pdf_parser.py` (lines 67, 90)
  - `src/api/routers/documents.py` (line 55)
  - `src/api/routers/chat.py` (line 49)
  - `src/finetuning/qa_generator.py` (line 55)
- Impact: Masks errors, makes debugging difficult, might hide security issues
- Fix approach: Catch specific exceptions (PDFError, ValueError, OCRError, etc.) and handle differently; log full tracebacks in development

### JWT Secret Key with Weak Default

**Issue:** Default SECRET_KEY in `src/api/auth.py` (line 17) is "CHANGE_ME_IN_PRODUCTION_USE_RANDOM_32_CHARS"
- Files: `src/api/auth.py` (line 17), `.env.example` (line 34)
- Impact: If .env is not configured, any JWT token can be forged; development defaults visible in version control
- Fix approach: Require SECRET_KEY to be set via environment at startup; fail fast if missing or too short in production mode

### String Concatenation in LLM Responses

**Issue:** Token concatenation in RAG pipeline and QA generator uses string concatenation
- Files: `src/rag/pipeline.py` (line 77), `src/rag/pipeline.py` (line 72)
- Impact: In-memory buffering of full response can consume excessive memory for long responses; no streaming memory optimization
- Fix approach: Use streaming response objects or chunked memory patterns; consider response size limits

### Manual Chunk ID Generation

**Issue:** Chunk IDs are hash-based deterministic strings but collision risk not addressed
- Files: `src/ingestion/chunker.py` (line 74), `src/ingestion/pdf_parser.py` (line 31)
- Impact: If doc hash changes or chunks are re-indexed, IDs could collide; no UUID fallback
- Fix approach: Use UUIDs or add timestamp/sequence to reduce collision risk; validate uniqueness on insert

## Known Bugs

### Fallback Tokenizer for Chinese Text

**Issue:** Jieba import is optional and silently falls back to character-level tokenization
- Files: `src/rag/hybrid_search.py` (lines 14-20)
- Impact: Without jieba installed, BM25 scoring becomes character-level, significantly reducing quality for Chinese NLP
- Workaround: Install jieba in production deployment
- Long-term fix: Make jieba a required dependency or implement comprehensive Chinese tokenizer

### Markdown Parsing in QA Generation

**Issue:** Manual markdown stripping in `_generate_for_chunk` assumes specific formatting
- Files: `src/finetuning/qa_generator.py` (lines 82-86)
- Impact: If LLM returns JSON without markdown or with different format, parsing fails; exception swallowed at caller level
- Workaround: Add explicit output format instructions to system prompt
- Fix approach: Use structured output parsing library or LLM response schema validation

### Milvus Collection Dimension Mismatch

**Issue:** No validation that new documents use same embedding dimension as existing collection
- Files: `src/ingestion/embedder.py` (lines 91-111)
- Impact: If user switches embedding models (e.g., nomic-embed-text 768d → mxbai-embed-large 1024d), insert fails silently or corrupts indices
- Workaround: Must run `reset_knowledge_base.py --vectors-only` before changing embedding models (documented in README)
- Fix approach: Add dimension check on collection load; raise clear error if mismatch; store embedding model name in collection metadata

### Missing Database Connection Pool Configuration

**Issue:** SQLAlchemy async engine created with default pool settings
- Files: `src/api/models/database.py` (line 16)
- Impact: Under load, connection pool exhaustion possible; no timeout or recycling configured
- Fix approach: Add pool_size, max_overflow, pool_recycle parameters; implement connection pooling best practices

## Security Considerations

### Secret Key Exposure in Default Configuration

**Risk:** Default SECRET_KEY visible in code and .env.example
- Files: `src/api/auth.py` (line 17), `.env.example` (line 34)
- Current mitigation: Relies on operator changing value before deployment
- Recommendations:
  - Fail fast at startup if running in production without SECRET_KEY set to non-default value
  - Remove default value; require env var to be set
  - Log warning if secret key has insufficient entropy (< 32 bytes)

### Weak Input Validation on File Upload

**Risk:** File size check is bypassable if request interrupted mid-upload
- Files: `src/api/routers/documents.py` (lines 44-48)
- Current mitigation: MAX_FILE_SIZE_MB = 50 enforced during streaming
- Recommendations:
  - Add file extension validation beyond suffix (check magic bytes)
  - Implement request timeout per file size
  - Add rate limiting per user on document uploads

### Prompt Injection Detection Incomplete

**Risk:** Pattern-based detection is regex-dependent; semantic attacks may bypass
- Files: `src/security/injection_detector.py`
- Current mitigation: Multiple layers (pattern → suspicious signals), but hardcoded English patterns
- Recommendations:
  - Add regex for additional Chinese jailbreak patterns
  - Consider integrating semantic similarity check with embeddings
  - Log all suspicious attempts for audit trail
  - Test against common DAN (Do Anything Now) variants

### Content Filter Overly Broad

**Risk:** Filtering logic substitutes matched content but doesn't reject request
- Files: `src/security/guardrail.py` (lines 55-60)
- Current mitigation: Output filtering sanitizes before response
- Recommendations:
  - Consider rejecting entire response if sensitive content detected (vs. replacing)
  - Add configurable policy: block vs. sanitize
  - Log all filter violations for audit
  - Test against edge cases (escaped patterns, homoglyphs)

### Database Connection URL in Code

**Risk:** Default PostgreSQL credentials visible in code
- Files: `src/api/models/database.py` (lines 11-14)
- Current mitigation: .env.example shows placeholder values
- Recommendations:
  - Remove all credentials from code; require DATABASE_URL env var
  - Add startup validation that credentials are different from defaults
  - Rotate PostgreSQL password regularly in production

### CORS Configuration Too Permissive

**Risk:** CORS uses allow_headers=["*"] which allows any header
- Files: `src/api/main.py` (line 56)
- Current mitigation: Explicit allow_origins list
- Recommendations:
  - Restrict allow_headers to specific list (Authorization, Content-Type, Accept)
  - Set allow_credentials=False unless CORS is truly needed with credentials
  - Add Origin header validation

## Performance Bottlenecks

### Vector Search Over-Fetching

**Issue:** Hybrid search retrieves 20 dense vectors then re-ranks with BM25
- Files: `src/rag/hybrid_search.py` (line 42)
- Problem: 20 vectors may be excessive for final top-k=5; wastes Milvus resources
- Cause: Conservative over-fetch strategy to ensure BM25 has enough candidates
- Improvement path: Implement adaptive over-fetch based on query length/complexity; cache BM25 corpus

### String Token Concatenation in Streaming

**Issue:** Token-by-token concatenation creates O(n²) string operations
- Files: `src/rag/pipeline.py` (line 72)
- Problem: Python string immutability means each += creates new string object
- Cause: Buffering entire response before memory save
- Improvement path: Use list.append() + ''.join() or streaming response object

### PDF Parser OCR Fallback Blocking

**Issue:** OCR on low-text pages is synchronous and blocking
- Files: `src/ingestion/pdf_parser.py` (lines 84-92)
- Problem: pytesseract.image_to_string() blocks entire ingestion pipeline
- Cause: No async wrapper or multiprocessing
- Improvement path: Use ProcessPoolExecutor for OCR; implement timeout; skip if timeout exceeded

### Milvus Index Parameters Not Tuned

**Issue:** IVF_FLAT index with default nlist=128 may not be optimal
- Files: `src/ingestion/embedder.py` (lines 101-108)
- Problem: Index parameters not tuned for collection size or query patterns
- Cause: Static configuration doesn't adapt to data growth
- Improvement path: Calculate nlist based on collection size; profile query latency; consider HNSW index for better performance

## Fragile Areas

### RAG Pipeline Memory Handling

**Issue:** ConversationBufferWindowMemory in RAG pipeline unbounded
- Files: `src/rag/pipeline.py` (line 46)
- Why fragile: Large conversation history consumes memory; window_k=10 may still accumulate
- Safe modification:
  - Add memory size limits (max tokens)
  - Implement per-user memory isolation
  - Add memory cleanup on session timeout
- Test coverage gaps: No tests for conversation memory overflow; no concurrent session isolation tests

### Hybrid Search Result Ranking

**Issue:** RRF fusion assumes equal weighting of dense + sparse signals
- Files: `src/rag/hybrid_search.py` (lines 65-70)
- Why fragile: RRF weights are hardcoded (k=60); no tuning for domain-specific queries
- Safe modification:
  - Add ablation tests comparing RRF vs. other fusion methods
  - Make k parameter configurable
  - Log intermediate dense/sparse scores for debugging
- Test coverage gaps: No tests validating ranking quality; no tests for edge cases (empty results, single result)

### Database Schema Migrations

**Issue:** SQLAlchemy models in code with no Alembic setup for migrations
- Files: `src/api/models/database.py` (lines 29-72)
- Why fragile: Schema changes require manual coordination; no rollback mechanism
- Safe modification:
  - Implement Alembic for schema versioning
  - Make migrations part of CI/CD
  - Test migrations with real data
- Test coverage gaps: No migration tests; no downtime-free upgrade tests

### Content Filter Pattern Matching

**Issue:** Regex patterns for sensitive content can be bypassed by simple obfuscation
- Files: `src/security/content_filter.py` (lines 29-47)
- Why fragile: Patterns don't handle variations (spaces, unicode, homoglyphs)
- Safe modification:
  - Add fuzzy matching or levenshtein distance checks
  - Test against corpus of real attacks
  - Add deny-list versioning and updates
- Test coverage gaps: Only 27 lines of test code; no adversarial test cases

## Scaling Limits

### Single Milvus Instance

**Current capacity:**
- Vector database Milvus designed for single-node deployment in Docker
- Tested up to ~100K documents without performance degradation
- Limit: Single node has memory limit (typically 8-16GB)

**Limit:** Reaches ~1M vectors on 16GB RAM; after that, search latency spikes
- Scaling path: Migrate to Milvus cluster; implement sharding by document type

### PostgreSQL Connection Pool

**Current capacity:**
- Default SQLAlchemy pool_size undefined (uses engine default)
- No per-user session limits

**Limit:** ~100 concurrent requests cause connection pool exhaustion
- Scaling path: Add connection pooling tier (PgBouncer); implement connection timeouts; rate limit by user

### LLM Concurrency

**Current capacity:**
- Single Ollama instance can handle 1-2 concurrent requests (gemma3:12b)
- Grok API has per-minute rate limits (not enforced in client)

**Limit:** More than 3 concurrent chat requests cause queuing/timeout
- Scaling path: Implement request queue; add Ollama clustering; implement exponential backoff for API rate limits

## Dependencies at Risk

### Langchain Ecosystem Fragmentation

**Risk:** LangChain + LlamaIndex + LangChain-Ollama + LangChain-OpenAI creates version hell
- Impact: Breaking changes across ecosystem (observed in 0.3.x updates)
- Migration plan: Pin exact versions; implement adapter layer for LLM calls; plan gradual migration to single LLM library

### Milvus Python SDK Stability

**Risk:** pymilvus 2.4.9 has occasional segfaults in collection operations
- Impact: Crashes during bulk inserts or schema changes
- Migration plan: Use Milvus REST API wrapper; monitor for pymilvus 2.5 release

### Presidio Dependency Optional

**Risk:** Microsoft Presidio (PII detection) is optional; silently disables if import fails
- Impact: Production deployment may run without PII filtering if dependency missing
- Migration plan: Make Presidio required; fail fast if missing; implement fallback regex-based PII detection

## Missing Critical Features

### Session Isolation & Multi-User Concurrency

**Problem:** Chat sessions stored in PostgreSQL but ConversationBufferWindowMemory is singleton
- Blocks: Multiple concurrent users share conversation history; privacy violation
- Test coverage: No concurrency tests in integration suite
- Fix: Implement per-user/per-session memory isolation

### Document Versioning

**Problem:** No tracking of document updates; re-ingesting same file creates duplicates
- Blocks: Cannot distinguish old vs. new versions of same document
- Test coverage: No tests for duplicate handling
- Fix: Add version field; implement upsert instead of insert

### Audit Trail

**Problem:** No logging of who uploaded documents, who queried, what was returned
- Blocks: Cannot audit for compliance; cannot track usage patterns
- Test coverage: No audit tests
- Fix: Log all user actions with timestamp, user ID, query, sources used

### Export/Reporting

**Problem:** No way to export chat history or generate reports
- Blocks: Users cannot save conversations or cite sources in documents
- Test coverage: Not applicable
- Fix: Implement conversation export endpoints (JSON, PDF)

## Test Coverage Gaps

### Unit Tests Minimal

**What's not tested:**
- `src/rag/pipeline.py` - No unit tests for query pipeline; no tests for memory management
- `src/api/routers/chat.py` - No tests for streaming response; no error scenario tests
- `src/api/routers/documents.py` - No tests for file validation; no tests for concurrent uploads
- `src/core/llm_factory.py` - No tests for provider switching; no tests for missing API keys

**Files:** `tests/unit/` contains 118 lines total across 3 files
**Risk:** High - Core RAG pipeline has zero test coverage

### Integration Tests Incomplete

**What's not tested:**
- End-to-end document ingestion to chat retrieval
- Multi-turn conversation with memory
- Concurrent requests under load
- Database schema integrity after migrations

**Files:** `tests/integration/test_api.py` - Only 51 lines covering health, auth, basic endpoints
**Risk:** Medium - Cannot validate full pipeline works

### Missing E2E Tests

**What's not tested:**
- Real document parsing with OCR fallback
- Vector search ranking quality
- Security guardrail effectiveness against actual attack vectors
- Streaming response streaming to browser

**Priority:** High - No confidence in production readiness

---

*Concerns audit: 2026-03-16*
