"""Phase 1 — Embedding Service
支援 Ollama（nomic-embed-text 等）及 OpenAI Embeddings。
Provider 由 EMBEDDING_PROVIDER 環境變數決定（ollama | openai）。
寫入 Milvus 向量資料庫，並在 PostgreSQL 記錄 metadata。
"""
from __future__ import annotations

import os
from typing import Optional

from loguru import logger
from pymilvus import (
    Collection,
    CollectionSchema,
    DataType,
    FieldSchema,
    connections,
    utility,
)

from ..core.llm_factory import build_embedder, get_embedding_dim
from .chunker import Chunk

COLLECTION_NAME = os.getenv("MILVUS_COLLECTION", "yiguandao_kb")


def _build_schema(embedding_dim: int) -> CollectionSchema:
    fields = [
        FieldSchema("chunk_id", DataType.VARCHAR, max_length=64, is_primary=True),
        FieldSchema("doc_hash", DataType.VARCHAR, max_length=32),
        FieldSchema("source", DataType.VARCHAR, max_length=512),
        FieldSchema("section", DataType.VARCHAR, max_length=128),
        FieldSchema("content", DataType.VARCHAR, max_length=4096),
        FieldSchema("token_count", DataType.INT32),
        FieldSchema("embedding", DataType.FLOAT_VECTOR, dim=embedding_dim),
    ]
    return CollectionSchema(fields, description="一貫道知識庫向量索引")


class EmbeddingService:
    """批次 Embedding + Milvus 寫入。"""

    def __init__(
        self,
        milvus_host: str | None = None,
        milvus_port: int | None = None,
        batch_size: int = 32,
        embedding_model: Optional[str] = None,
    ) -> None:
        host = milvus_host or os.getenv("MILVUS_HOST", "localhost")
        port = milvus_port or int(os.getenv("MILVUS_PORT", "19530"))
        self.batch_size = batch_size
        self._embedder = build_embedder(model=embedding_model)
        self._embedding_dim = get_embedding_dim()
        connections.connect("default", host=host, port=port)
        self._collection = self._get_or_create_collection()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def embed_and_store(self, chunks: list[Chunk]) -> int:
        """Embed chunks in batches and upsert into Milvus. Returns count inserted."""
        stored = 0
        for i in range(0, len(chunks), self.batch_size):
            batch = chunks[i : i + self.batch_size]
            texts = [c.content for c in batch]
            embeddings = self._embedder.embed_documents(texts)

            data = [
                [c.chunk_id for c in batch],
                [c.doc_hash for c in batch],
                [c.source for c in batch],
                [c.section for c in batch],
                [c.content[:4090] for c in batch],
                [c.token_count for c in batch],
                embeddings,
            ]
            self._collection.insert(data)
            stored += len(batch)
            logger.info(f"Embedded & stored batch {i // self.batch_size + 1}: {len(batch)} chunks")

        self._collection.flush()
        return stored

    def embed_query(self, text: str) -> list[float]:
        return self._embedder.embed_query(text)

    # ------------------------------------------------------------------

    def _get_or_create_collection(self) -> Collection:
        if utility.has_collection(COLLECTION_NAME):
            col = Collection(COLLECTION_NAME)
            col.load()
            return col

        schema = _build_schema(self._embedding_dim)
        col = Collection(COLLECTION_NAME, schema)

        # IVF_FLAT index for cosine similarity
        col.create_index(
            "embedding",
            {
                "index_type": "IVF_FLAT",
                "metric_type": "IP",  # Inner Product ≈ cosine on normalised vectors
                "params": {"nlist": 128},
            },
        )
        col.load()
        logger.info(f"Created Milvus collection: {COLLECTION_NAME}")
        return col
