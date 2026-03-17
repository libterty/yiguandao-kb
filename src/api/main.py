"""Phase 5 — FastAPI Application Entry Point"""
from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from loguru import logger
from prometheus_fastapi_instrumentator import Instrumentator
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from src.infrastructure.persistence.database import create_tables
from .routers import auth, chat, documents

# ---- Rate Limiter -------------------------------------------------- #
# 依來源 IP 進行請求頻率限制，防止濫用
limiter = Limiter(key_func=get_remote_address)


# ---- App Lifespan -------------------------------------------------- #

@asynccontextmanager
async def lifespan(app: FastAPI):
    """應用程式生命週期管理。

    啟動時：建立資料庫資料表（若不存在）
    關閉時：執行清理工作
    """
    logger.info("🚀 Starting 一貫道知識庫系統...")
    await create_tables()  # 確保 PostgreSQL 資料表已建立
    logger.success("✅ Database tables ready")
    yield
    logger.info("🛑 Shutting down...")


# ---- Application --------------------------------------------------- #

app = FastAPI(
    title="一貫道內部知識庫系統",
    description="基於 RAG 架構的一貫道典籍智慧問答系統",
    version="1.0.0",
    lifespan=lifespan,
    # 正式環境關閉 Swagger UI（/docs），避免暴露 API 文件
    docs_url="/docs" if os.getenv("APP_ENV") != "production" else None,
)

# 掛載速率限制器與例外處理器
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS 設定：允許的前端來源（多個來源用逗號分隔）
origins = os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["*"],
)

# Prometheus 指標暴露（監控用），路徑：/metrics
Instrumentator().instrument(app).expose(app, endpoint="/metrics")

# 掛載所有路由模組
app.include_router(auth.router)        # /api/auth/*
app.include_router(chat.router)        # /api/chat/*
app.include_router(documents.router)   # /api/documents/*

# 掛載前端靜態檔案（若前端目錄存在）
frontend_path = os.path.join(os.path.dirname(__file__), "..", "..", "frontend")
if os.path.isdir(frontend_path):
    app.mount("/", StaticFiles(directory=frontend_path, html=True), name="static")


# ---- Health Check -------------------------------------------------- #

@app.get("/health", tags=["System"])
async def health():
    """健康檢查端點，供 Docker / K8s 探針使用。"""
    return {"status": "ok", "version": "1.0.0"}


# ---- Global Error Handler ------------------------------------------ #

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """全域例外處理器。

    捕捉所有未被個別路由處理的例外，
    記錄完整 stack trace 後回傳通用錯誤訊息給使用者（不洩漏內部細節）。
    """
    logger.exception(f"Unhandled exception: {exc}")
    return JSONResponse(
        status_code=500,
        content={"detail": "系統發生內部錯誤，請聯絡管理員"},
    )
