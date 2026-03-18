"""問答 Service（業務邏輯層）。

將完整的 RAG 問答流程從 router 抽離，符合 SRP：
    - Router：只處理 HTTP 協議（SSE 格式、狀態碼）
    - ChatService：協調安全檢查、查詢強化、搜索、LLM 生成

所有依賴透過建構子注入（DIP）。
"""
from __future__ import annotations

from typing import TYPE_CHECKING, AsyncIterator, Callable

from langchain.memory import ConversationBufferWindowMemory
from langchain.schema import AIMessage, HumanMessage, SystemMessage
from loguru import logger

from src.core.domain.search_result import SearchResult
from src.core.interfaces.query_enhancer import IQueryEnhancer
from src.core.interfaces.search import ISearchEngine
from src.core.interfaces.security import IInputValidator, IOutputSanitizer

if TYPE_CHECKING:
    from src.infrastructure.repositories.session_repository import SQLAlchemyChatSessionRepository

# System Prompt 定義助理角色與行為約束
_SYSTEM_PROMPT = """你是一位熟悉一貫道教義的智慧助理，名為「道輝」。
請依據以下從典籍中擷取的參考段落，以誠摯、謙遜的口吻回答問題。
若參考段落中未包含相關資訊，請誠實說明「典籍中未有明確記載」，切勿自行捏造。
回答應以繁體中文撰寫，語調莊重而親切。

【參考段落】
{context}
"""


class ChatService:
    """問答業務邏輯服務。

    職責（SRP，每項委派給注入的依賴）：
        1. 輸入驗證   → IInputValidator
        2. 查詢強化   → IQueryEnhancer
        3. 混合搜索   → ISearchEngine
        4. LLM 串流生成 → LLM（透過 ILLMProvider 建立）
        5. 輸出過濾   → IOutputSanitizer
        6. 對話記憶   → ConversationBufferWindowMemory（per session）
    """

    def __init__(
        self,
        input_validator: IInputValidator,
        output_sanitizer: IOutputSanitizer,
        query_enhancer: IQueryEnhancer,
        search_engine: ISearchEngine,
        llm,  # BaseLanguageModel（由 ILLMProvider.build_llm() 建立）
        embed_query_fn: Callable[[str], list[float]],
        memory_window: int = 10,
    ) -> None:
        self._input_validator = input_validator
        self._output_sanitizer = output_sanitizer
        self._query_enhancer = query_enhancer
        self._search_engine = search_engine
        self._llm = llm
        self._embed_query = embed_query_fn
        self._memory_window = memory_window
        # per-session 對話記憶（key: session_id）
        self._memories: dict[str, ConversationBufferWindowMemory] = {}

    async def stream_answer(
        self,
        question: str,
        session_id: str = "default",
        session_repo: SQLAlchemyChatSessionRepository | None = None,
    ) -> AsyncIterator[str]:
        """執行完整 RAG 問答流程，以 async generator 串流回傳 token。

        Args:
            question:     已通過 DTO 驗證的使用者問題
            session_id:   對話 session 識別碼
            session_repo: DB session repository，用於持久化對話歷史並在重啟後重建記憶

        Yields:
            LLM 逐 token 輸出（已過輸出過濾）
        """
        # 1. 安全檢查與輸入清洗（由 IInputValidator 負責）
        clean_input = self._input_validator.check_input(question)

        # 2. 查詢強化：術語正規化（由 IQueryEnhancer 負責）
        enhanced_query = self._query_enhancer.enhance_query(clean_input)

        # 3. 向量化 + 混合搜索（由 ISearchEngine 負責）
        query_embedding = self._embed_query(enhanced_query)
        results = self._search_engine.search(enhanced_query, query_embedding)

        # 4. 組裝 Context
        context = self._build_context(results)

        # 5. 組裝訊息列表（含對話歷史）
        memory = self._get_memory(session_id)

        # 若 in-memory 為空且有 DB repo，從 DB 重建對話記憶（container 重啟後）
        if session_repo is not None and not memory.chat_memory.messages:
            await self._restore_memory_from_db(memory, session_id, session_repo)

        history = memory.load_memory_variables({}).get("history", "")
        messages = [SystemMessage(content=_SYSTEM_PROMPT.format(context=context))]
        if history:
            messages.append(AIMessage(content=history))
        messages.append(HumanMessage(content=question))

        # 6. LLM 串流生成 + 輸出過濾
        full_response = ""
        async for chunk in self._llm.astream(messages):
            token = chunk.content
            full_response += token
            safe_token = self._output_sanitizer.sanitize_output(token)
            yield safe_token

        # 7. 儲存對話記憶（in-memory + DB）
        memory.save_context({"input": question}, {"output": full_response})
        if session_repo is not None:
            await session_repo.ensure_session(session_id)
            await session_repo.save_message(session_id, "user", question)
            await session_repo.save_message(session_id, "assistant", full_response)

        logger.info(
            f"[ChatService] session={session_id} "
            f"q_len={len(question)} a_len={len(full_response)}"
        )

    def get_sources(self, question: str) -> list[dict]:
        """取得問題的相關典籍來源（不執行 LLM）。"""
        enhanced_query = self._query_enhancer.enhance_query(question)
        query_embedding = self._embed_query(enhanced_query)
        results = self._search_engine.search(enhanced_query, query_embedding)
        return [
            {"source": r.source, "section": r.section, "score": round(r.score, 4)}
            for r in results
        ]

    async def _restore_memory_from_db(
        self,
        memory: ConversationBufferWindowMemory,
        session_id: str,
        session_repo: SQLAlchemyChatSessionRepository,
    ) -> None:
        """從 DB 載入近期對話歷史，重建 in-memory 記憶（container 重啟後使用）。"""
        rows = await session_repo.get_recent_messages(session_id, limit=self._memory_window * 2)
        for role, content in rows:
            if role == "user":
                memory.chat_memory.add_user_message(content)
            else:
                memory.chat_memory.add_ai_message(content)
        if rows:
            logger.info(f"[ChatService] session={session_id} restored {len(rows)} messages from DB")

    def _get_memory(self, session_id: str) -> ConversationBufferWindowMemory:
        """取得或建立指定 session 的對話記憶。"""
        if session_id not in self._memories:
            self._memories[session_id] = ConversationBufferWindowMemory(
                k=self._memory_window
            )
        return self._memories[session_id]

    @staticmethod
    def _build_context(results: list[SearchResult]) -> str:
        """將搜索結果格式化為 System Prompt 的參考段落文字。"""
        if not results:
            return "（未找到相關段落）"
        parts = []
        for i, r in enumerate(results, start=1):
            section_label = f"【{r.section}】" if r.section else ""
            parts.append(f"[{i}] {section_label}{r.content}")
        return "\n\n".join(parts)
