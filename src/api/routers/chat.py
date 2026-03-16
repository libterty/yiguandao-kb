"""Phase 5 — Chat Router (streaming SSE)"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from loguru import logger

from ...rag.pipeline import RAGPipeline
from ...security.guardrail import SecurityError, SecurityGuardrail
from ..auth import get_current_user
from ..models.schemas import ChatRequest, ChatResponse, SourceDocument

router = APIRouter(prefix="/api/chat", tags=["Chat"])

# Singleton instances (in production, use DI container)
_rag_pipeline: RAGPipeline | None = None
_guardrail = SecurityGuardrail()


def get_rag_pipeline() -> RAGPipeline:
    global _rag_pipeline
    if _rag_pipeline is None:
        _rag_pipeline = RAGPipeline()
    return _rag_pipeline


@router.post("/query")
async def chat_query(
    request: ChatRequest,
    current_user=Depends(get_current_user),
):
    """Stream chat response via Server-Sent Events."""
    try:
        clean_input = _guardrail.check_input(request.question)
    except SecurityError as e:
        raise HTTPException(status_code=400, detail=str(e))

    pipeline = get_rag_pipeline()
    session_id = request.session_id or str(uuid.uuid4())

    async def event_stream():
        try:
            async for token in pipeline.query(clean_input, session_id=session_id):
                safe_token = _guardrail.sanitize_output(token)
                yield f"data: {safe_token}\n\n"
            yield "data: [DONE]\n\n"
        except Exception as exc:
            logger.exception(f"[Chat] Stream error: {exc}")
            yield "data: [ERROR] 系統發生錯誤，請稍後再試\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.post("/query/sync", response_model=ChatResponse)
async def chat_query_sync(
    request: ChatRequest,
    current_user=Depends(get_current_user),
):
    """Non-streaming chat for simple clients."""
    try:
        clean_input = _guardrail.check_input(request.question)
    except SecurityError as e:
        raise HTTPException(status_code=400, detail=str(e))

    pipeline = get_rag_pipeline()
    session_id = request.session_id or str(uuid.uuid4())

    full_answer = ""
    async for token in pipeline.query(clean_input, session_id=session_id):
        full_answer += token

    safe_answer = _guardrail.sanitize_output(full_answer)
    sources = pipeline.get_sources(clean_input)

    return ChatResponse(
        answer=safe_answer,
        session_id=session_id,
        sources=[SourceDocument(**s) for s in sources],
    )
