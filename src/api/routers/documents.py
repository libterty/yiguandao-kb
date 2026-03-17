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

# 允許上傳的檔案格式
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".doc"}
# 檔案大小上限（MB）
MAX_FILE_SIZE_MB = 50

# Singleton 模式，避免重複初始化 IngestionPipeline（含 Milvus 連線）
_ingestion_pipeline: IngestionPipeline | None = None


def get_pipeline() -> IngestionPipeline:
    """懶載入 IngestionPipeline。"""
    global _ingestion_pipeline
    if _ingestion_pipeline is None:
        _ingestion_pipeline = IngestionPipeline()
    return _ingestion_pipeline


@router.post("/upload", response_model=UploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    current_user=Depends(require_role("editor", "admin")),  # 只有 editor/admin 可上傳
    db: AsyncSession = Depends(get_db),
):
    """上傳文件並匯入知識庫。

    流程：
        1. 驗證檔案格式
        2. 串流寫入臨時檔案（防止大檔案耗盡記憶體）
        3. 執行 IngestionPipeline（解析 → 切塊 → 向量化 → Milvus）
        4. 將文件 metadata 儲存至 PostgreSQL
        5. 刪除臨時檔案

    需要 editor 或 admin 角色。
    """
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"不支援的檔案格式: {suffix}")

    # 串流寫入臨時檔案（每次讀取 1MB，避免大檔案一次載入記憶體）
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        size = 0
        while chunk := await file.read(1024 * 1024):  # 每次讀取 1 MB
            size += len(chunk)
            if size > MAX_FILE_SIZE_MB * 1024 * 1024:
                raise HTTPException(status_code=413, detail=f"檔案超過 {MAX_FILE_SIZE_MB}MB 限制")
            tmp.write(chunk)
        tmp_path = Path(tmp.name)

    try:
        pipeline = get_pipeline()
        result = pipeline.ingest_file(tmp_path)  # 執行完整匯入流程
    except Exception as exc:
        logger.exception(f"Ingestion failed: {exc}")
        raise HTTPException(status_code=500, detail=f"文件處理失敗: {str(exc)}")
    finally:
        # 無論成功或失敗都刪除臨時檔案，避免磁碟空間洩漏
        tmp_path.unlink(missing_ok=True)

    # 將文件 metadata 記錄到 PostgreSQL（方便管理介面查詢已匯入的文件）
    doc = Document(
        filename=file.filename,
        doc_hash=result["doc_hash"],     # SHA-256 指紋，防止重複匯入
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
    current_user=Depends(require_role("viewer", "editor", "admin")),  # 所有登入角色可查看
    db: AsyncSession = Depends(get_db),
):
    """列出所有已匯入的文件（依上傳時間倒序排列）。"""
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
