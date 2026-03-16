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

from .models.database import create_tables
from .routers import auth, chat, documents

# ---- Rate Limiter -------------------------------------------------- #
limiter = Limiter(key_func=get_remote_address)


# ---- App Lifespan -------------------------------------------------- #

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("🚀 Starting 一貫道知識庫系統...")
    await create_tables()
    logger.success("✅ Database tables ready")
    yield
    logger.info("🛑 Shutting down...")


# ---- Application --------------------------------------------------- #

app = FastAPI(
    title="一貫道內部知識庫系統",
    description="基於 RAG 架構的一貫道典籍智慧問答系統",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if os.getenv("APP_ENV") != "production" else None,
)

# Rate limiting
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS
origins = os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["*"],
)

# Prometheus metrics
Instrumentator().instrument(app).expose(app, endpoint="/metrics")

# Routers
app.include_router(auth.router)
app.include_router(chat.router)
app.include_router(documents.router)

# Serve frontend
frontend_path = os.path.join(os.path.dirname(__file__), "..", "..", "frontend")
if os.path.isdir(frontend_path):
    app.mount("/", StaticFiles(directory=frontend_path, html=True), name="static")


# ---- Health Check -------------------------------------------------- #

@app.get("/health", tags=["System"])
async def health():
    return {"status": "ok", "version": "1.0.0"}


# ---- Global Error Handler ------------------------------------------ #

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception(f"Unhandled exception: {exc}")
    return JSONResponse(
        status_code=500,
        content={"detail": "系統發生內部錯誤，請聯絡管理員"},
    )
