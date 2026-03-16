"""Phase 1 — Ingestion Pipeline
orchestrates: parse → chunk → embed → store
"""
from __future__ import annotations

from pathlib import Path

from loguru import logger

from .chunker import SmartChunker
from .embedder import EmbeddingService
from .pdf_parser import DocumentParser


class IngestionPipeline:
    """One-stop entry point for document ingestion."""

    def __init__(
        self,
        milvus_host: str = "localhost",
        milvus_port: int = 19530,
    ) -> None:
        self._parser = DocumentParser()
        self._chunker = SmartChunker(max_tokens=512, chunk_overlap=64)
        self._embedder = EmbeddingService(milvus_host=milvus_host, milvus_port=milvus_port)

    def ingest_file(self, path: str | Path) -> dict:
        path = Path(path)
        logger.info(f"[Pipeline] Ingesting: {path.name}")

        doc = self._parser.parse(path)
        chunks = self._chunker.chunk(doc)
        stored = self._embedder.embed_and_store(chunks)

        result = {
            "filename": path.name,
            "doc_hash": doc.doc_hash,
            "pages": doc.pages,
            "chunks": len(chunks),
            "stored": stored,
        }
        logger.success(f"[Pipeline] Done: {result}")
        return result

    def ingest_directory(self, directory: str | Path) -> list[dict]:
        directory = Path(directory)
        supported = {".pdf", ".docx", ".doc"}
        files = [f for f in directory.iterdir() if f.suffix.lower() in supported]
        logger.info(f"[Pipeline] Found {len(files)} documents in {directory}")
        return [self.ingest_file(f) for f in files]
