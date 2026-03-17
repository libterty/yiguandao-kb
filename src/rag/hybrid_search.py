"""Phase 2 — Hybrid Search (Dense Vector + BM25 Sparse)
使用 Reciprocal Rank Fusion (RRF) 合併兩路結果。

實作 ISearchEngine 介面，ChatService 透過介面依賴此類別。
"""
from __future__ import annotations

from collections import defaultdict

from rank_bm25 import BM25Okapi
from loguru import logger

from src.core.domain.search_result import SearchResult
from src.core.interfaces.retriever import IVectorRetriever
from src.core.interfaces.search import ISearchEngine


def _tokenize_zh(text: str) -> list[str]:
    """中文分詞函式。

    優先使用 jieba 做詞語切分（如「修行方法」→ [「修行」,「方法」]），
    若 jieba 未安裝則 fallback 到字元切分（每個漢字獨立）。
    jieba 分詞能讓 BM25 更準確地匹配詞語而非單字。
    """
    try:
        import jieba  # type: ignore
        return list(jieba.cut(text))
    except ImportError:
        return list(text)


class HybridSearchEngine(ISearchEngine):
    """混合搜索引擎，結合向量搜索（Dense）與 BM25 關鍵字搜索（Sparse）。

    工作流程：
        1. 向量搜索：廣撒網，取 dense_top_k（預設 20）筆語意相近的候選
        2. BM25 搜索：在 20 筆候選上計算關鍵字匹配分數
        3. RRF 融合：依兩路排名合成最終分數，取 final_top_k（預設 5）筆

    為什麼不直接對全庫做 BM25？
        全庫可能有數千個切塊，每次搜索做全庫 BM25 太慢。
        先用向量搜索縮小到 20 個候選再做 BM25，兼顧速度與效果。

    RRF 公式：score = Σ 1 / (k + rank_i)，k=60 為平滑係數
    """

    RRF_K = 60  # RRF 平滑係數，學術論文推薦值（Cormack et al., 2009）

    def __init__(
        self,
        retriever: IVectorRetriever,
        dense_top_k: int = 20,
        final_top_k: int = 5,
    ) -> None:
        """
        Args:
            retriever:    Milvus 向量搜索器
            dense_top_k:  向量搜索初始召回數（需大於 final_top_k，供 BM25 重排序）
            final_top_k:  最終輸入 LLM 的結果數量
        """
        self._retriever = retriever
        self.dense_top_k = dense_top_k
        self.final_top_k = final_top_k

    def search(self, query: str, query_embedding: list[float]) -> list[SearchResult]:
        """執行混合搜索，回傳 RRF 融合後的最終結果。

        Args:
            query:           使用者查詢文字（用於 BM25 關鍵字比對）
            query_embedding: 查詢文字的向量（用於 Milvus 向量搜索）

        Returns:
            依 RRF 分數排序的前 final_top_k 筆結果
        """
        # 1. 向量搜索：取 dense_top_k 筆，故意多取以提供 BM25 充足的候選池
        dense_results = self._retriever.search(query_embedding, top_k=self.dense_top_k)
        if not dense_results:
            return []

        # 2. 對向量搜索的候選結果做 BM25 關鍵字評分
        corpus = [r.content for r in dense_results]
        tokenized_corpus = [_tokenize_zh(doc) for doc in corpus]
        bm25 = BM25Okapi(tokenized_corpus)
        tokenized_query = _tokenize_zh(query)
        bm25_scores = bm25.get_scores(tokenized_query)  # 每個候選的 BM25 分數

        # 3. 建立排名映射（chunk_id → 排名，從 1 開始）
        # 向量排名：依向量搜索回傳順序（已由 Milvus 依相似度排序）
        dense_rank = {r.chunk_id: rank for rank, r in enumerate(dense_results, start=1)}
        # BM25 排名：依 BM25 分數從高到低排序後建立排名
        bm25_rank = {
            dense_results[idx].chunk_id: rank
            for rank, idx in enumerate(
                sorted(range(len(bm25_scores)), key=lambda i: -bm25_scores[i]), start=1
            )
        }

        # 4. RRF 融合：每筆結果的最終分數 = 向量貢獻 + BM25 貢獻
        #    公式：1/(60 + 向量排名) + 1/(60 + BM25排名)
        #    k=60 確保排名靠前的貢獻大，但不會完全壓過排名較後的結果
        rrf_scores: dict[str, float] = defaultdict(float)
        for chunk_id in dense_rank:
            rrf_scores[chunk_id] += 1.0 / (self.RRF_K + dense_rank[chunk_id])
        for chunk_id in bm25_rank:
            rrf_scores[chunk_id] += 1.0 / (self.RRF_K + bm25_rank[chunk_id])

        # 5. 依 RRF 分數排序，取前 final_top_k 筆
        chunk_map = {r.chunk_id: r for r in dense_results}
        ranked = sorted(rrf_scores.items(), key=lambda x: -x[1])

        results = []
        for chunk_id, score in ranked[: self.final_top_k]:
            if chunk_id in chunk_map:
                result = chunk_map[chunk_id]
                # 將 RRF 融合後的新分數覆寫原始向量分數
                results.append(
                    SearchResult(
                        chunk_id=result.chunk_id,
                        content=result.content,
                        source=result.source,
                        section=result.section,
                        score=score,  # RRF 融合分數
                    )
                )

        logger.debug(f"Hybrid search: {len(results)} final results after RRF fusion")
        return results
