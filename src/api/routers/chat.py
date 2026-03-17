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

# Singleton 模式：整個應用程式共用同一個 RAGPipeline 實例
# 正式環境建議改用 DI Container（如 dependency_injector）管理
_rag_pipeline: RAGPipeline | None = None
_guardrail = SecurityGuardrail()


def get_rag_pipeline() -> RAGPipeline:
    """懶載入 RAGPipeline（第一次呼叫時才初始化，避免啟動過慢）。"""
    global _rag_pipeline
    if _rag_pipeline is None:
        _rag_pipeline = RAGPipeline()
    return _rag_pipeline


@router.post("/query")
async def chat_query(
    request: ChatRequest,
    current_user=Depends(get_current_user),  # 需要登入才能使用
):
    """串流問答端點（Server-Sent Events）。

    回應格式為 text/event-stream，每個 token 以 `data: token\\n\\n` 格式推送，
    最後以 `data: [DONE]\\n\\n` 表示結束。

    前端使用 EventSource 或 fetch + ReadableStream 接收。
    """
    # 安全檢查：過濾注入攻擊與有害內容
    try:
        clean_input = _guardrail.check_input(request.question)
    except SecurityError as e:
        raise HTTPException(status_code=400, detail=str(e))

    pipeline = get_rag_pipeline()
    session_id = request.session_id or str(uuid.uuid4())

    async def event_stream():
        """非同步生成器，逐 token 推送 SSE 事件。"""
        try:
            async for token in pipeline.query(clean_input, session_id=session_id):
                # 每個 token 都先過濾輸出，防止機密詞外洩
                safe_token = _guardrail.sanitize_output(token)
                yield f"data: {safe_token}\n\n"
            yield "data: [DONE]\n\n"  # 通知前端串流結束
        except Exception as exc:
            logger.exception(f"[Chat] Stream error: {exc}")
            yield "data: [ERROR] 系統發生錯誤，請稍後再試\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.post("/query/sync", response_model=ChatResponse)
async def chat_query_sync(
    request: ChatRequest,
    current_user=Depends(get_current_user),
):
    """非串流問答端點（等待完整回答後一次回傳）。

    適用於不支援 SSE 的簡單客戶端（如 curl、Postman 測試）。
    回應額外包含引用的典籍來源資訊（sources）。
    """
    try:
        clean_input = _guardrail.check_input(request.question)
    except SecurityError as e:
        raise HTTPException(status_code=400, detail=str(e))

    pipeline = get_rag_pipeline()
    session_id = request.session_id or str(uuid.uuid4())

    # 收集所有 token 組成完整回答
    full_answer = ""
    async for token in pipeline.query(clean_input, session_id=session_id):
        full_answer += token

    # 輸出過濾
    safe_answer = _guardrail.sanitize_output(full_answer)
    # 取得引用的典籍來源（給前端顯示「參考資料」）
    sources = pipeline.get_sources(clean_input)

    return ChatResponse(
        answer=safe_answer,
        session_id=session_id,
        sources=[SourceDocument(**s) for s in sources],
    )
