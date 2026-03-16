"""LLM & Embedding Factory
支援三種 provider：
  - ollama  : 本機 Ollama（Gemma3、Gemma2 等）
  - grok    : xAI Grok（OpenAI 相容 API）
  - openai  : OpenAI（保留相容，作為 fallback）

環境變數：
  LLM_PROVIDER          ollama | grok | openai   (default: ollama)
  LLM_MODEL             模型名稱                  (default 依 provider)
  OLLAMA_BASE_URL       Ollama 服務位址           (default: http://localhost:11434)
  GROK_API_KEY          xAI API Key              (grok 模式必填)
  EMBEDDING_PROVIDER    ollama | openai           (default: 同 LLM_PROVIDER 若為 ollama，否則 openai)
  EMBEDDING_MODEL       Embedding 模型名稱
  EMBEDDING_DIM         向量維度整數              (default 依 model 自動推斷)
"""
from __future__ import annotations

import os
from functools import lru_cache
from typing import Union

from langchain.schema.embeddings import Embeddings
from langchain.schema.language_model import BaseLanguageModel
from loguru import logger


# ── Default model names per provider ──────────────────────────────────
_LLM_DEFAULTS = {
    "ollama": "gemma3:12b",
    "grok": "grok-beta",
    "openai": "gpt-4o",
}

_EMBED_DEFAULTS = {
    "ollama": "nomic-embed-text",
    "openai": "text-embedding-3-large",
}

# Known embedding dimensions (model → dim)
_EMBED_DIMS: dict[str, int] = {
    "nomic-embed-text": 768,
    "mxbai-embed-large": 1024,
    "bge-m3": 1024,
    "bge-large-zh": 1024,
    "text-embedding-3-large": 3072,
    "text-embedding-3-small": 1536,
    "text-embedding-ada-002": 1536,
}


def get_embedding_dim() -> int:
    """Return the vector dimension for the configured embedding model."""
    # Explicit override always wins
    if explicit := os.getenv("EMBEDDING_DIM"):
        return int(explicit)

    model = os.getenv("EMBEDDING_MODEL", _EMBED_DEFAULTS.get(_embedding_provider(), "nomic-embed-text"))
    dim = _EMBED_DIMS.get(model)
    if dim:
        return dim

    # Unknown model — return a safe default and warn
    logger.warning(
        f"Unknown embedding model '{model}'. "
        "Set EMBEDDING_DIM explicitly. Falling back to 768."
    )
    return 768


def _llm_provider() -> str:
    return os.getenv("LLM_PROVIDER", "ollama").lower()


def _embedding_provider() -> str:
    ep = os.getenv("EMBEDDING_PROVIDER", "").lower()
    if ep:
        return ep
    # default: mirror LLM provider if ollama, otherwise openai
    return "ollama" if _llm_provider() == "ollama" else "openai"


# ── LLM builder ───────────────────────────────────────────────────────

def build_llm(
    model: str | None = None,
    temperature: float = 0.3,
    streaming: bool = True,
) -> BaseLanguageModel:
    provider = _llm_provider()
    model = model or os.getenv("LLM_MODEL", _LLM_DEFAULTS.get(provider, "gemma3:12b"))

    if provider == "ollama":
        return _build_ollama_llm(model, temperature, streaming)
    if provider == "grok":
        return _build_grok_llm(model, temperature, streaming)
    if provider == "openai":
        return _build_openai_llm(model, temperature, streaming)

    raise ValueError(f"Unknown LLM_PROVIDER: '{provider}'. Choose ollama | grok | openai")


def _build_ollama_llm(model: str, temperature: float, streaming: bool):
    from langchain_ollama import ChatOllama

    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    logger.info(f"[LLMFactory] Ollama LLM — model={model} base_url={base_url}")
    return ChatOllama(
        model=model,
        base_url=base_url,
        temperature=temperature,
        # Ollama streaming works via astream() natively
    )


def _build_grok_llm(model: str, temperature: float, streaming: bool):
    from langchain_openai import ChatOpenAI

    api_key = os.getenv("GROK_API_KEY")
    if not api_key:
        raise EnvironmentError("GROK_API_KEY is required when LLM_PROVIDER=grok")

    logger.info(f"[LLMFactory] xAI Grok LLM — model={model}")
    return ChatOpenAI(
        model=model,
        api_key=api_key,
        base_url="https://api.x.ai/v1",
        temperature=temperature,
        streaming=streaming,
    )


def _build_openai_llm(model: str, temperature: float, streaming: bool):
    from langchain_openai import ChatOpenAI

    logger.info(f"[LLMFactory] OpenAI LLM — model={model}")
    return ChatOpenAI(model=model, temperature=temperature, streaming=streaming)


# ── Embedding builder ─────────────────────────────────────────────────

def build_embedder(model: str | None = None) -> Embeddings:
    provider = _embedding_provider()
    model = model or os.getenv(
        "EMBEDDING_MODEL", _EMBED_DEFAULTS.get(provider, "nomic-embed-text")
    )

    if provider == "ollama":
        return _build_ollama_embedder(model)
    if provider == "openai":
        return _build_openai_embedder(model)

    raise ValueError(f"Unknown EMBEDDING_PROVIDER: '{provider}'. Choose ollama | openai")


def _build_ollama_embedder(model: str) -> Embeddings:
    from langchain_ollama import OllamaEmbeddings

    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    logger.info(f"[LLMFactory] Ollama Embeddings — model={model} base_url={base_url}")
    return OllamaEmbeddings(model=model, base_url=base_url)


def _build_openai_embedder(model: str) -> Embeddings:
    from langchain_openai import OpenAIEmbeddings

    logger.info(f"[LLMFactory] OpenAI Embeddings — model={model}")
    return OpenAIEmbeddings(model=model)
