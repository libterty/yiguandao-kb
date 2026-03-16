# Coding Conventions

**Analysis Date:** 2026-03-16

## Naming Patterns

**Files:**
- Module files use lowercase with underscores: `pdf_parser.py`, `injection_detector.py`, `llm_factory.py`
- Package directories use lowercase: `ingestion/`, `rag/`, `security/`, `finetuning/`, `api/`
- Routers use lowercase: `chat.py`, `documents.py`, `auth.py`

**Functions:**
- Snake_case for all functions: `parse()`, `chunk()`, `get_current_user()`, `create_access_token()`
- Private functions prefixed with underscore: `_parse_pdf()`, `_ocr_page()`, `_build_context()`, `_token_len()`
- Factory functions use `build_` or `get_` prefix: `build_llm()`, `build_embedder()`, `get_current_user()`, `get_rag_pipeline()`

**Variables:**
- Snake_case throughout: `query_embedding`, `chunk_overlap`, `max_tokens`, `password_context`
- Constants in UPPER_CASE: `COLLECTION_NAME`, `DEFAULT_TOP_K`, `MAX_INPUT_LENGTH`, `ALGORITHM`, `SECRET_KEY`
- Private module-level constants prefixed with underscore: `_YIGUANDAO_SEPARATORS`, `_INJECTION_PATTERNS`, `_LLM_DEFAULTS`
- Abbreviated variable names allowed in comprehensions: `r` for result, `i` for index, `t` for text

**Types:**
- Dataclasses use PascalCase: `Chunk`, `ParsedDocument`, `SearchResult`, `DetectionResult`, `SourceDocument`
- Enum classes use PascalCase: `ThreatLevel`
- Type aliases use PascalCase: `BaseLanguageModel`, `Embeddings`

**Classes:**
- PascalCase for all classes: `SmartChunker`, `DocumentParser`, `RAGPipeline`, `MilvusRetriever`
- Decorator functions with class-like purpose use PascalCase: not observed in codebase but follow Python convention

## Code Style

**Formatting:**
- No explicit formatter configured (black/ruff not in pyproject.toml)
- Line length: appears to follow 88-100 character limit based on code samples
- Imports use `from __future__ import annotations` at top of every module for PEP 563 compatibility
- Four-space indentation (standard Python)

**Linting:**
- No explicit linter configuration in pyproject.toml (no flake8, pylint, or ruff config)
- No pre-commit hooks configured
- Code appears to follow PEP 8 conventions

## Import Organization

**Order:**
1. `from __future__ import annotations` (always first, PEP 563)
2. Standard library imports: `os`, `hashlib`, `io`, `re`, etc.
3. Third-party imports: `fastapi`, `sqlalchemy`, `pydantic`, `loguru`, `langchain`, etc.
4. Relative imports from project: `from ..core.llm_factory import build_llm`

**Examples:**
```python
# src/api/main.py
from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from loguru import logger
from prometheus_fastapi_instrumentator import Instrumentator

from .models.database import create_tables
from .routers import auth, chat, documents
```

```python
# src/rag/pipeline.py
from __future__ import annotations

import os
from typing import AsyncIterator, Optional

from langchain.memory import ConversationBufferWindowMemory
from langchain.schema import HumanMessage, SystemMessage, AIMessage
from loguru import logger

from ..core.llm_factory import build_llm
from ..ingestion.embedder import EmbeddingService
```

**Path Aliases:**
- Not used in codebase; full relative paths are used consistently
- Relative imports use dot notation: `from ..core.llm_factory`, `from ..security.guardrail`

## Error Handling

**Patterns:**
- Explicit exception catching with specific exception types (not bare `except:`)
- Log exceptions with `logger.exception()` or `logger.warning()`
- Raise `ValueError` for invalid input/configuration: `raise ValueError(f"Unknown LLM_PROVIDER: '{provider}'")`
- Raise `EnvironmentError` for missing required configuration: `raise EnvironmentError("GROK_API_KEY is required when LLM_PROVIDER=grok")`
- Raise `HTTPException` in FastAPI routes for HTTP responses: `HTTPException(status_code=400, detail="message")`

**Examples:**
```python
# src/core/llm_factory.py
if not api_key:
    raise EnvironmentError("GROK_API_KEY is required when LLM_PROVIDER=grok")

# src/api/routers/chat.py
try:
    clean_input = _guardrail.check_input(request.question)
except SecurityError as e:
    raise HTTPException(status_code=400, detail=str(e))

# src/ingestion/pdf_parser.py
try:
    with pdfplumber.open(path) as pdf:
        # ...
except Exception as exc:
    logger.warning(f"pdfplumber failed ({exc}), falling back to pypdf")
    texts, page_count = self._parse_pdf_fallback(path)
```

## Logging

**Framework:** loguru (imported as `from loguru import logger`)

**Patterns:**
- Use consistent log levels:
  - `logger.info()` for general informational messages
  - `logger.success()` for successful completion of major operations
  - `logger.warning()` for potential issues or fallback behavior
  - `logger.debug()` for detailed diagnostic information
  - `logger.exception()` for exception context with full stack trace

**Examples:**
```python
logger.info(f"Parsing document: {path.name}")
logger.success("✅ Database tables ready")
logger.warning(f"pdfplumber failed ({exc}), falling back to pypdf")
logger.debug(f"Vector search returned {len(hits)} results")
logger.exception(f"Unhandled exception: {exc}")
logger.warning(f"[Security] Injection blocked: {label} | input_preview={text[:80]!r}")
```

**Bracket notation:**
- Include context in brackets for categorization: `[LLMFactory]`, `[RAG]`, `[Chat]`, `[Security]`
- Include session_id or relevant identifiers in brackets when available

## Comments

**When to Comment:**
- Explain *why* not what — code is self-documenting for what
- Use comments for domain knowledge that may not be obvious: `# rough char estimate`, `# Ollama streaming works via astream() natively`
- Document strategy and trade-offs: `# rough char estimate` before multiplying by 4
- Mark fallback logic and non-obvious patterns

**JSDoc/TSDoc:**
- Module-level docstrings present in all files (using triple quotes)
- Example: `"""Phase 5 — FastAPI Application Entry Point"""`
- Function docstrings used for public APIs: see `RAGPipeline.query()`, `DocumentParser.parse()`
- Docstrings describe purpose, not parameters

**Examples:**
```python
# src/ingestion/chunker.py
"""Phase 1 — Smart Chunker
策略：語意段落優先 → 固定 Token 大小 fallback，保留一貫道章節結構。
"""

# In code
self._splitter = RecursiveCharacterTextSplitter(
    separators=_YIGUANDAO_SEPARATORS,
    chunk_size=max_tokens * 4,   # rough char estimate
    chunk_overlap=chunk_overlap * 4,
    length_function=self._token_len,
    is_separator_regex=True,
)
```

## Function Design

**Size:**
- Typical function: 10-30 lines
- Max: ~100 lines before extracting helpers
- Example: `SmartChunker._parse_pdf()` is 20 lines, `RAGPipeline.query()` is 30 lines

**Parameters:**
- Use type hints for all parameters: `def chunk(self, doc: ParsedDocument) -> list[Chunk]:`
- Optional parameters use `Optional[T]` or `T | None` syntax: `Optional[int] = None`, `str | None = None`
- Default values provided when appropriate: `max_tokens: int = 512`, `top_k: int = DEFAULT_TOP_K`
- Dependency injection via parameters for FastAPI routes: `current_user=Depends(get_current_user)`

**Return Values:**
- All functions specify return type: `-> list[Chunk]`, `-> AsyncIterator[str]`, `-> None`
- Return early from guard clauses: see `InjectionDetector.detect()` returns early on failures
- Return data objects (dataclasses or Pydantic models) instead of tuples where possible

**Examples:**
```python
# Clear signature with types
def chunk(self, doc: ParsedDocument) -> list[Chunk]:

# Optional parameter
def build_llm(
    model: str | None = None,
    temperature: float = 0.3,
    streaming: bool = True,
) -> BaseLanguageModel:

# Dependency injection
async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
```

## Module Design

**Exports:**
- Package `__init__.py` files re-export key classes/functions for public API
- Example `src/rag/__init__.py`:
  ```python
  from .hybrid_search import HybridSearchEngine
  from .pipeline import RAGPipeline
  from .retriever import MilvusRetriever
  ```
- Enable `from src.rag import RAGPipeline` instead of `from src.rag.pipeline import RAGPipeline`

**Barrel Files:**
- Used in `src/security/__init__.py`, `src/finetuning/__init__.py`, `src/rag/__init__.py`
- Consolidate related exports at package level
- Not used in `src/api/` (routers imported individually)

**Singleton Pattern:**
- Chat router uses module-level singletons with lazy initialization:
  ```python
  _rag_pipeline: RAGPipeline | None = None

  def get_rag_pipeline() -> RAGPipeline:
      global _rag_pipeline
      if _rag_pipeline is None:
          _rag_pipeline = RAGPipeline()
      return _rag_pipeline
  ```
- Comment indicates: "in production, use DI container"

**Dataclass Usage:**
- Used for data containers with `field(default_factory=dict)` for mutable defaults
- Example: `Chunk`, `ParsedDocument`, `SearchResult`, `DetectionResult`
- Include `__post_init__()` for computed fields: `ParsedDocument` computes `doc_hash` from content

---

*Convention analysis: 2026-03-16*
