"""Pydantic 請求/回應資料結構定義。"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    """問答請求的資料結構。

    Attributes:
        question:   使用者問題（1-2000 字元）
        session_id: 對話 session 識別碼，用於保持對話記憶
    """
    question: str = Field(..., min_length=1, max_length=2000, description="用戶問題")
    session_id: str = Field(default="default", max_length=64)


class SourceDocument(BaseModel):
    """引用的典籍來源資訊。

    Attributes:
        source:  來源文件路徑或名稱
        section: 所屬章節（如「第三章」）
        score:   與問題的相似度分數（RRF 融合後）
    """
    source: str
    section: str
    score: float


class ChatResponse(BaseModel):
    """問答回應的資料結構（非串流版本）。

    Attributes:
        answer:     LLM 生成的完整回答
        session_id: 本次對話的 session 識別碼
        sources:    引用的典籍段落來源列表
        created_at: 回應產生時間
    """
    answer: str
    session_id: str
    sources: list[SourceDocument] = []
    created_at: datetime = Field(default_factory=datetime.utcnow)


class UploadResponse(BaseModel):
    """文件上傳回應的資料結構。

    Attributes:
        filename: 原始檔案名稱
        doc_hash: 文件 SHA-256 指紋（前 16 碼）
        pages:    文件總頁數
        chunks:   切割後的切塊總數
        stored:   成功寫入 Milvus 的切塊數量
        message:  操作結果訊息
    """
    filename: str
    doc_hash: str
    pages: int
    chunks: int
    stored: int
    message: str = "文件已成功匯入知識庫"


class UserCreate(BaseModel):
    """建立使用者的請求資料結構。

    Attributes:
        username: 使用者名稱（3-50 字元）
        password: 明文密碼（至少 8 字元，儲存時會雜湊）
        role:     角色（viewer | editor | admin）
    """
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=8)
    role: str = Field(default="viewer", pattern="^(viewer|editor|admin)$")


class Token(BaseModel):
    """JWT Token 回應資料結構。"""
    access_token: str
    token_type: str = "bearer"


class HealthResponse(BaseModel):
    """健康檢查回應資料結構。"""
    status: str
    version: str = "1.0.0"
    timestamp: datetime = Field(default_factory=datetime.utcnow)
