"""Phase 5 — Document Upload Router"""
from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from ...ingestion.pipeline import IngestionPipeline
from ..auth import require_role
from ..models.database import Document, get_db
from ..models.schemas import UploadResponse

router = APIRouter(prefix="/api/documents", tags=["Documents"])

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".doc"}
MAX_FILE_SIZE_MB = 50

_ingestion_pipeline: IngestionPipeline | None = None


def get_pipeline() -> IngestionPipeline:
    global _ingestion_pipeline
    if _ingestion_pipeline is None:
        _ingestion_pipeline = IngestionPipeline()
    return _ingestion_pipeline


@router.post("/upload", response_model=UploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    current_user=Depends(require_role("editor", "admin")),
    db: AsyncSession = Depends(get_db),
):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"不支援的檔案格式: {suffix}")

    # Stream to temp file
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        size = 0
        while chunk := await file.read(1024 * 1024):  # 1 MB chunks
            size += len(chunk)
            if size > MAX_FILE_SIZE_MB * 1024 * 1024:
                raise HTTPException(status_code=413, detail=f"檔案超過 {MAX_FILE_SIZE_MB}MB 限制")
            tmp.write(chunk)
        tmp_path = Path(tmp.name)

    try:
        pipeline = get_pipeline()
        result = pipeline.ingest_file(tmp_path)
    except Exception as exc:
        logger.exception(f"Ingestion failed: {exc}")
        raise HTTPException(status_code=500, detail=f"文件處理失敗: {str(exc)}")
    finally:
        tmp_path.unlink(missing_ok=True)

    # Save metadata to PostgreSQL
    doc = Document(
        filename=file.filename,
        doc_hash=result["doc_hash"],
        pages=result["pages"],
        chunk_count=result["chunks"],
        uploaded_by=current_user.id,
    )
    db.add(doc)
    await db.commit()

    return UploadResponse(
        filename=file.filename,
        doc_hash=result["doc_hash"],
        pages=result["pages"],
        chunks=result["chunks"],
        stored=result["stored"],
    )


@router.get("/list")
async def list_documents(
    current_user=Depends(require_role("viewer", "editor", "admin")),
    db: AsyncSession = Depends(get_db),
):
    from sqlalchemy import select
    result = await db.execute(select(Document).order_by(Document.uploaded_at.desc()))
    docs = result.scalars().all()
    return [
        {
            "id": d.id,
            "filename": d.filename,
            "doc_hash": d.doc_hash,
            "pages": d.pages,
            "chunk_count": d.chunk_count,
            "uploaded_at": d.uploaded_at,
        }
        for d in docs
    ]
