"""Phase 2 — Hybrid Search (Dense Vector + BM25 Sparse)
使用 Reciprocal Rank Fusion (RRF) 合併兩路結果。
"""
from __future__ import annotations

from collections import defaultdict

from rank_bm25 import BM25Okapi
from loguru import logger

from .retriever import MilvusRetriever, SearchResult


def _tokenize_zh(text: str) -> list[str]:
    """Simple character-level tokenizer for Chinese (replace with jieba for production)."""
    try:
        import jieba  # type: ignore
        return list(jieba.cut(text))
    except ImportError:
        return list(text)


class HybridSearchEngine:
    """
    Hybrid search combining dense vector retrieval (Milvus) with
    sparse BM25 over the retrieved candidates.

    RRF score = Σ 1 / (k + rank_i)  where k=60
    """

    RRF_K = 60

    def __init__(
        self,
        retriever: MilvusRetriever,
        dense_top_k: int = 20,
        final_top_k: int = 5,
    ) -> None:
        self._retriever = retriever
        self.dense_top_k = dense_top_k
        self.final_top_k = final_top_k

    def search(self, query: str, query_embedding: list[float]) -> list[SearchResult]:
        # 1. Dense retrieval (over-fetch for BM25 rerank)
        dense_results = self._retriever.search(query_embedding, top_k=self.dense_top_k)
        if not dense_results:
            return []

        # 2. BM25 over the dense candidates
        corpus = [r.content for r in dense_results]
        tokenized_corpus = [_tokenize_zh(doc) for doc in corpus]
        bm25 = BM25Okapi(tokenized_corpus)
        tokenized_query = _tokenize_zh(query)
        bm25_scores = bm25.get_scores(tokenized_query)

        # 3. Build rank maps
        dense_rank = {r.chunk_id: rank for rank, r in enumerate(dense_results, start=1)}
        bm25_rank = {
            dense_results[idx].chunk_id: rank
            for rank, idx in enumerate(
                sorted(range(len(bm25_scores)), key=lambda i: -bm25_scores[i]), start=1
            )
        }

        # 4. RRF fusion
        rrf_scores: dict[str, float] = defaultdict(float)
        for chunk_id in dense_rank:
            rrf_scores[chunk_id] += 1.0 / (self.RRF_K + dense_rank[chunk_id])
        for chunk_id in bm25_rank:
            rrf_scores[chunk_id] += 1.0 / (self.RRF_K + bm25_rank[chunk_id])

        chunk_map = {r.chunk_id: r for r in dense_results}
        ranked = sorted(rrf_scores.items(), key=lambda x: -x[1])

        results = []
        for chunk_id, score in ranked[: self.final_top_k]:
            if chunk_id in chunk_map:
                result = chunk_map[chunk_id]
                results.append(
                    SearchResult(
                        chunk_id=result.chunk_id,
                        content=result.content,
                        source=result.source,
                        section=result.section,
                        score=score,
                    )
                )

        logger.debug(f"Hybrid search: {len(results)} final results after RRF fusion")
        return results
