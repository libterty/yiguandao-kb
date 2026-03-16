"""Pydantic request/response schemas."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000, description="用戶問題")
    session_id: str = Field(default="default", max_length=64)


class SourceDocument(BaseModel):
    source: str
    section: str
    score: float


class ChatResponse(BaseModel):
    answer: str
    session_id: str
    sources: list[SourceDocument] = []
    created_at: datetime = Field(default_factory=datetime.utcnow)


class UploadResponse(BaseModel):
    filename: str
    doc_hash: str
    pages: int
    chunks: int
    stored: int
    message: str = "文件已成功匯入知識庫"


class UserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=8)
    role: str = Field(default="viewer", pattern="^(viewer|editor|admin)$")


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class HealthResponse(BaseModel):
    status: str
    version: str = "1.0.0"
    timestamp: datetime = Field(default_factory=datetime.utcnow)
