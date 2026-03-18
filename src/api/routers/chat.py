"""Chat Router（精簡 HTTP 層）。

Router 只負責：
    - 接收 HTTP 請求、驗證 DTO
    - 呼叫 ChatService（業務邏輯）
    - 格式化 SSE 串流或 JSON 回應

安全檢查、查詢強化、搜索、LLM 生成均已移至 ChatService。
"""
from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from loguru import logger

from src.api.auth import get_current_user
from src.api.dependencies import get_chat_service, get_session_repo
from src.application.dto.chat_dto import ChatRequestDTO, ChatResponseDTO, SourceDocumentDTO
from src.application.services.chat_service import ChatService
from src.core.exceptions import SecurityError
from src.infrastructure.repositories.session_repository import SQLAlchemyChatSessionRepository

router = APIRouter(prefix="/api/chat", tags=["Chat"])

ChatServiceDep = Annotated[ChatService, Depends(get_chat_service)]
SessionRepoDep = Annotated[SQLAlchemyChatSessionRepository, Depends(get_session_repo)]


@router.post("/query")
async def chat_query(
    request: ChatRequestDTO,
    current_user=Depends(get_current_user),
    chat_service: ChatServiceDep = None,
    session_repo: SessionRepoDep = None,
):
    """串流問答端點（Server-Sent Events）。

    回應格式為 text/event-stream，每個 token 以 `data: token\\n\\n` 格式推送，
    最後以 `data: [DONE]\\n\\n` 表示結束。
    """
    session_id = request.session_id or str(uuid.uuid4())

    async def event_stream():
        try:
            async for token in chat_service.stream_answer(
                request.question, session_id, session_repo
            ):
                yield f"data: {token}\n\n"
            yield "data: [DONE]\n\n"
        except SecurityError as e:
            yield f"data: [ERROR] {e}\n\n"
        except Exception as exc:
            logger.exception(f"[Chat] Stream error: {exc}")
            yield "data: [ERROR] 系統發生錯誤，請稍後再試\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.post("/query/sync", response_model=ChatResponseDTO)
async def chat_query_sync(
    request: ChatRequestDTO,
    current_user=Depends(get_current_user),
    chat_service: ChatServiceDep = None,
    session_repo: SessionRepoDep = None,
):
    """非串流問答端點（等待完整回答後一次回傳）。"""
    session_id = request.session_id or str(uuid.uuid4())

    try:
        tokens: list[str] = []
        async for token in chat_service.stream_answer(request.question, session_id, session_repo):
            tokens.append(token)
    except SecurityError as e:
        raise HTTPException(status_code=400, detail=str(e))

    answer = "".join(tokens)
    sources = chat_service.get_sources(request.question)

    return ChatResponseDTO(
        answer=answer,
        session_id=session_id,
        sources=[SourceDocumentDTO(**s) for s in sources],
    )
