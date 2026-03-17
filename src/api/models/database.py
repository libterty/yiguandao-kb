"""PostgreSQL 資料模型與 Session 管理（SQLAlchemy async）。"""
from __future__ import annotations

import os
from datetime import datetime

from sqlalchemy import Column, DateTime, Integer, String, Text, ForeignKey
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, relationship

# 資料庫連線字串（透過環境變數設定）
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://yiguandao:secret@localhost:5432/yiguandao_kb",
)

# 非同步 SQLAlchemy Engine
# pool_pre_ping=True：每次取出連線前先 ping，自動重連斷線的連線
engine = create_async_engine(DATABASE_URL, echo=False, pool_pre_ping=True)
# expire_on_commit=False：commit 後不自動過期 ORM 物件，避免非同步環境下的 lazy load 問題
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def get_db() -> AsyncSession:
    """FastAPI Dependency：提供資料庫 Session，請求結束後自動關閉。"""
    async with AsyncSessionLocal() as session:
        yield session


class Base(DeclarativeBase):
    """所有 ORM 模型的基礎類別。"""
    pass


class User(Base):
    """使用者資料表。

    角色（role）說明：
        viewer: 只能查詢問答
        editor: 可上傳文件 + 查詢問答
        admin:  完整系統管理權限
    """
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, nullable=False, index=True)
    hashed_password = Column(String(128), nullable=False)  # bcrypt 雜湊，不儲存明文
    role = Column(String(20), default="viewer")  # viewer | editor | admin
    created_at = Column(DateTime, default=datetime.utcnow)
    # 一對多關聯：一個使用者可有多個對話 session
    sessions = relationship("ChatSession", back_populates="user", lazy="dynamic")


class ChatSession(Base):
    """對話 Session 資料表。

    每個 session 對應一組連續的問答對話，
    session_id 為 UUID 字串，由前端或後端自動產生。
    """
    __tablename__ = "chat_sessions"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String(64), unique=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)  # 可匿名
    created_at = Column(DateTime, default=datetime.utcnow)
    user = relationship("User", back_populates="sessions")
    # 一對多關聯：一個 session 包含多條訊息
    messages = relationship("ChatMessage", back_populates="session", lazy="dynamic")


class ChatMessage(Base):
    """對話訊息資料表。

    Attributes:
        role:    訊息角色，"user" 為使用者輸入，"assistant" 為 AI 回答
        content: 訊息文字內容
    """
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String(64), ForeignKey("chat_sessions.session_id"), index=True)
    role = Column(String(16))  # user | assistant
    content = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    session = relationship("ChatSession", back_populates="messages")


class Document(Base):
    """已匯入文件的 metadata 資料表。

    Milvus 儲存向量與內容，PostgreSQL 儲存文件的管理資訊（誰上傳、何時上傳）。
    doc_hash 為 SHA-256 指紋，用於防止同一文件重複匯入。
    """
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String(255), nullable=False)
    doc_hash = Column(String(32), unique=True, index=True)  # 文件唯一指紋
    pages = Column(Integer)
    chunk_count = Column(Integer)  # 切割後的切塊總數
    uploaded_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    uploaded_at = Column(DateTime, default=datetime.utcnow)


async def create_tables() -> None:
    """建立所有資料表（若不存在）。應用程式啟動時呼叫。"""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
