"""通用 Response DTO。"""
from __future__ import annotations

from pydantic import BaseModel, Field


class ErrorResponse(BaseModel):
    """統一錯誤回應格式。"""

    detail: str
    error_code: str | None = None


class PaginatedResponse(BaseModel):
    """分頁回應格式。"""

    items: list
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)
