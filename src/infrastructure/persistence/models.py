"""PostgreSQL ORM 模型定義。

從 src/api/models/database.py 搬移至此，ORM 模型屬於 infrastructure 層，
不應與 API 層耦合（符合 SRP：API 層不應擁有資料庫模型）。
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from src.infrastructure.persistence.database import Base


class User(Base):
    """使用者資料表。

    角色說明：
        viewer: 只能查詢問答
        editor: 可上傳文件 + 查詢問答
        admin:  完整系統管理權限
    """

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, nullable=False, index=True)
    hashed_password = Column(String(128), nullable=False)
    role = Column(String(20), default="viewer")
    created_at = Column(DateTime, default=datetime.utcnow)

    sessions = relationship("ChatSession", back_populates="user", lazy="dynamic")


class ChatSession(Base):
    """對話 Session 資料表。

    session_id 為 UUID 字串，由前端或後端自動產生。
    """

    __tablename__ = "chat_sessions"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String(64), unique=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="sessions")
    messages = relationship("ChatMessage", back_populates="session", lazy="dynamic")


class ChatMessage(Base):
    """對話訊息資料表。

    Attributes:
        role:    "user" 或 "assistant"
        content: 訊息文字
    """

    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String(64), ForeignKey("chat_sessions.session_id"), index=True)
    role = Column(String(16))
    content = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)

    session = relationship("ChatSession", back_populates="messages")


class Document(Base):
    """已匯入文件的 metadata 資料表。

    Milvus 儲存向量與內容，PostgreSQL 儲存文件的管理資訊。
    doc_hash 為 SHA-256 指紋，用於防止同一文件重複匯入。
    """

    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String(255), nullable=False)
    doc_hash = Column(String(32), unique=True, index=True)
    pages = Column(Integer)
    chunk_count = Column(Integer)
    uploaded_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    uploaded_at = Column(DateTime, default=datetime.utcnow)
