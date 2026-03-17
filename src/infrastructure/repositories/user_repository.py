"""SQLAlchemy 使用者 Repository 實作。"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.interfaces.repository import IUserRepository
from src.infrastructure.persistence.models import User


class SQLAlchemyUserRepository(IUserRepository):
    """以 SQLAlchemy 實作的使用者資料存取層。

    路由層不直接使用 SQLAlchemy，只依賴 IUserRepository 介面。
    可在測試中替換為 InMemoryUserRepository，無需真實資料庫。
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def find_by_username(self, username: str) -> User | None:
        result = await self._session.execute(
            select(User).where(User.username == username)
        )
        return result.scalar_one_or_none()

    async def create(
        self,
        username: str,
        hashed_password: str,
        role: str,
    ) -> User:
        user = User(
            username=username,
            hashed_password=hashed_password,
            role=role,
        )
        self._session.add(user)
        await self._session.commit()
        await self._session.refresh(user)
        return user
