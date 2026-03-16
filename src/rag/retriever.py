"""Phase 2 — Milvus Vector Retriever"""
from __future__ import annotations

import os
from dataclasses import dataclass

from pymilvus import Collection, connections, utility
from loguru import logger

COLLECTION_NAME = os.getenv("MILVUS_COLLECTION", "yiguandao_kb")
DEFAULT_TOP_K = 10
OUTPUT_FIELDS = ["chunk_id", "doc_hash", "source", "section", "content", "token_count"]


@dataclass
class SearchResult:
    chunk_id: str
    content: str
    source: str
    section: str
    score: float


class MilvusRetriever:
    def __init__(self, host: str = "localhost", port: int = 19530) -> None:
        connections.connect("default", host=host, port=port)
        self._ready = utility.has_collection(COLLECTION_NAME)
        if self._ready:
            self._collection = Collection(COLLECTION_NAME)
            self._collection.load()
        else:
            self._collection = None
            logger.warning(f"Milvus collection '{COLLECTION_NAME}' 尚未建立，請先匯入文件。")

    def search(self, query_embedding: list[float], top_k: int = DEFAULT_TOP_K) -> list[SearchResult]:
        if not self._ready:
            return []
        results = self._collection.search(
            data=[query_embedding],
            anns_field="embedding",
            param={"metric_type": "IP", "params": {"nprobe": 16}},
            limit=top_k,
            output_fields=OUTPUT_FIELDS,
        )
        hits = []
        for hit in results[0]:
            entity = hit.entity
            hits.append(
                SearchResult(
                    chunk_id=entity.get("chunk_id") or "",
                    content=entity.get("content") or "",
                    source=entity.get("source") or "",
                    section=entity.get("section") or "",
                    score=float(hit.score),
                )
            )
        logger.debug(f"Vector search returned {len(hits)} results")
        return hits
