"""SQLAlchemy 對話 Session / Message Repository 實作。"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.infrastructure.persistence.models import ChatMessage, ChatSession


class SQLAlchemyChatSessionRepository:
    """對話 Session 與訊息的資料存取層。

    ChatService 透過此 Repository 在重啟後從 DB 重建 in-memory 對話記憶。
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def ensure_session(self, session_id: str) -> None:
        """若 session_id 不存在則建立（冪等）。"""
        result = await self._session.execute(
            select(ChatSession).where(ChatSession.session_id == session_id)
        )
        if result.scalar_one_or_none() is None:
            self._session.add(ChatSession(session_id=session_id))
            await self._session.commit()

    async def get_recent_messages(
        self, session_id: str, limit: int = 20
    ) -> list[tuple[str, str]]:
        """回傳最近 limit 筆訊息，按時間升序排列。

        Returns:
            [(role, content), ...]，role 為 "user" 或 "assistant"
        """
        result = await self._session.execute(
            select(ChatMessage.role, ChatMessage.content)
            .where(ChatMessage.session_id == session_id)
            .order_by(ChatMessage.id.desc())
            .limit(limit)
        )
        rows = result.all()
        # 反轉為時間升序
        return [(r.role, r.content) for r in reversed(rows)]

    async def save_message(self, session_id: str, role: str, content: str) -> None:
        """儲存單筆訊息（user 或 assistant）。"""
        self._session.add(
            ChatMessage(session_id=session_id, role=role, content=content)
        )
        await self._session.commit()
