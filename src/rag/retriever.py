"""Phase 2 — Milvus Vector Retriever"""
from __future__ import annotations

import os
from dataclasses import dataclass

from pymilvus import Collection, connections, utility
from loguru import logger

COLLECTION_NAME = os.getenv("MILVUS_COLLECTION", "yiguandao_kb")
DEFAULT_TOP_K = 10
# 查詢時要從 Milvus 取回的欄位列表（不含 embedding，避免回傳大量浮點數）
OUTPUT_FIELDS = ["chunk_id", "doc_hash", "source", "section", "content", "token_count"]


@dataclass
class SearchResult:
    """單筆向量搜索結果。

    Attributes:
        chunk_id: 切塊唯一識別碼
        content:  切塊原文內容
        source:   來源文件路徑
        section:  所屬章節名稱
        score:    與查詢向量的相似度分數（Inner Product，越高越相近）
    """
    chunk_id: str
    content: str
    source: str
    section: str
    score: float


class MilvusRetriever:
    """Milvus 向量搜索器，負責密集向量（Dense）檢索。

    查詢時將問題向量與所有已存切塊比對，回傳最相似的 top-k 筆。
    """

    def __init__(self, host: str = "localhost", port: int = 19530) -> None:
        connections.connect("default", host=host, port=port)
        self._ready = utility.has_collection(COLLECTION_NAME)
        if self._ready:
            self._collection = Collection(COLLECTION_NAME)
            self._collection.load()  # 將 Collection 載入記憶體，加速查詢
        else:
            self._collection = None
            logger.warning(f"Milvus collection '{COLLECTION_NAME}' 尚未建立，請先匯入文件。")

    def search(self, query_embedding: list[float], top_k: int = DEFAULT_TOP_K) -> list[SearchResult]:
        """執行向量相似度搜索。

        Args:
            query_embedding: 查詢問題的向量表示
            top_k: 回傳結果數量（HybridSearch 會要求取 20 筆供後續 BM25 重排序）

        Returns:
            依相似度排序的 SearchResult 列表

        搜索參數說明：
            metric_type=IP : 用內積（Inner Product）計算相似度
            nprobe=16       : 搜索向量空間中最近的 16 個 cluster（越大越準但越慢）
        """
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
