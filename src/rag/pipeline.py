"""Phase 2 — RAG Pipeline
整合 Hybrid Search + LLM 生成，支援多輪對話記憶。
"""
from __future__ import annotations

import os
from typing import AsyncIterator, Optional

from langchain.memory import ConversationBufferWindowMemory
from langchain.schema import HumanMessage, SystemMessage, AIMessage
from loguru import logger

from ..core.llm_factory import build_llm
from ..ingestion.embedder import EmbeddingService
from ..finetuning.prompt_optimizer import PromptOptimizer
from .hybrid_search import HybridSearchEngine
from .retriever import MilvusRetriever, SearchResult

_SYSTEM_PROMPT = """你是一位熟悉一貫道教義的智慧助理，名為「道輝」。
請依據以下從典籍中擷取的參考段落，以誠摯、謙遜的口吻回答問題。
若參考段落中未包含相關資訊，請誠實說明「典籍中未有明確記載」，切勿自行捏造。
回答應以繁體中文撰寫，語調莊重而親切。

【參考段落】
{context}
"""


class RAGPipeline:
    def __init__(
        self,
        milvus_host: str | None = None,
        milvus_port: int | None = None,
        llm_model: Optional[str] = None,
        memory_window: int = 10,
    ) -> None:
        host = milvus_host or os.getenv("MILVUS_HOST", "localhost")
        port = milvus_port or int(os.getenv("MILVUS_PORT", "19530"))
        retriever = MilvusRetriever(host=host, port=port)
        embedder = EmbeddingService(milvus_host=host, milvus_port=port)

        self._search = HybridSearchEngine(retriever, dense_top_k=20, final_top_k=5)
        self._embedder = embedder
        self._prompt_optimizer = PromptOptimizer()
        self._llm = build_llm(model=llm_model, temperature=0.3, streaming=True)
        self._memory = ConversationBufferWindowMemory(k=memory_window)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def query(self, question: str, session_id: str = "default") -> AsyncIterator[str]:
        """Return an async generator streaming the LLM response."""
        # 1. Enhance query with domain glossary
        enhanced_query = self._prompt_optimizer.enhance_query(question)

        # 2. Hybrid search
        query_embedding = self._embedder.embed_query(enhanced_query)
        search_results = self._search.search(enhanced_query, query_embedding)

        # 3. Build context
        context = self._build_context(search_results)

        # 4. Build messages
        history = self._memory.load_memory_variables({}).get("history", "")
        messages = [
            SystemMessage(content=_SYSTEM_PROMPT.format(context=context)),
        ]
        if history:
            messages.append(AIMessage(content=history))
        messages.append(HumanMessage(content=question))

        # 5. Stream LLM response
        full_response = ""
        async for chunk in self._llm.astream(messages):
            token = chunk.content
            full_response += token
            yield token

        # 6. Save to memory
        self._memory.save_context({"input": question}, {"output": full_response})
        logger.info(f"[RAG] session={session_id} q_len={len(question)} a_len={len(full_response)}")

    def get_sources(self, question: str) -> list[dict]:
        query_embedding = self._embedder.embed_query(question)
        results = self._search.search(question, query_embedding)
        return [
            {"source": r.source, "section": r.section, "score": round(r.score, 4)}
            for r in results
        ]

    # ------------------------------------------------------------------

    @staticmethod
    def _build_context(results: list[SearchResult]) -> str:
        if not results:
            return "（未找到相關段落）"
        parts = []
        for i, r in enumerate(results, start=1):
            section_label = f"【{r.section}】" if r.section else ""
            parts.append(f"[{i}] {section_label}{r.content}")
        return "\n\n".join(parts)
