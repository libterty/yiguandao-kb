"""文件相關 DTO。"""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class UploadResponseDTO(BaseModel):
    """文件上傳回應 DTO。"""

    filename: str
    doc_hash: str
    pages: int = Field(ge=0)
    chunks: int = Field(ge=0)
    stored: int = Field(ge=0)
    message: str = "文件已成功匯入知識庫"


class DocumentListItemDTO(BaseModel):
    """文件列表項目 DTO。"""

    id: int
    filename: str
    doc_hash: str
    pages: int
    chunk_count: int
    uploaded_at: datetime
