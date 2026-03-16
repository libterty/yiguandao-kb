"""Phase 1 — Document Parser
支援 PDF / DOCX / TXT，含中文 OCR fallback。
"""
from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import pdfplumber
import pytesseract
from loguru import logger
from PIL import Image
from pypdf import PdfReader
from unstructured.partition.auto import partition


@dataclass
class ParsedDocument:
    source: str
    content: str
    pages: int
    language: str = "zh-TW"
    doc_hash: str = field(default="")
    metadata: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.doc_hash:
            self.doc_hash = hashlib.sha256(self.content.encode()).hexdigest()[:16]


class DocumentParser:
    """多格式文件解析器，優先使用 pdfplumber，失敗時自動 OCR。"""

    SUPPORTED_SUFFIXES = {".pdf", ".docx", ".doc", ".txt"}

    def parse(self, path: str | Path) -> ParsedDocument:
        path = Path(path)
        if path.suffix.lower() not in self.SUPPORTED_SUFFIXES:
            raise ValueError(f"Unsupported file type: {path.suffix}")

        logger.info(f"Parsing document: {path.name}")

        if path.suffix.lower() == ".pdf":
            return self._parse_pdf(path)
        return self._parse_generic(path)

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _parse_pdf(self, path: Path) -> ParsedDocument:
        texts: list[str] = []
        page_count = 0

        try:
            with pdfplumber.open(path) as pdf:
                page_count = len(pdf.pages)
                for page in pdf.pages:
                    text = page.extract_text() or ""
                    if len(text.strip()) < 20:
                        # Fallback to OCR for image-based pages
                        text = self._ocr_page(page)
                    texts.append(text)
        except Exception as exc:
            logger.warning(f"pdfplumber failed ({exc}), falling back to pypdf")
            texts, page_count = self._parse_pdf_fallback(path)

        content = "\n\n".join(t for t in texts if t.strip())
        return ParsedDocument(
            source=str(path),
            content=content,
            pages=page_count,
            metadata={"filename": path.name, "parser": "pdfplumber"},
        )

    def _parse_pdf_fallback(self, path: Path) -> tuple[list[str], int]:
        reader = PdfReader(str(path))
        texts = [page.extract_text() or "" for page in reader.pages]
        return texts, len(reader.pages)

    def _ocr_page(self, page) -> str:
        try:
            img = page.to_image(resolution=300).original
            if not isinstance(img, Image.Image):
                img = Image.fromarray(img)
            return pytesseract.image_to_string(img, lang="chi_tra+eng")
        except Exception as exc:
            logger.debug(f"OCR failed for page: {exc}")
            return ""

    def _parse_generic(self, path: Path) -> ParsedDocument:
        elements = partition(filename=str(path))
        content = "\n\n".join(str(el) for el in elements)
        return ParsedDocument(
            source=str(path),
            content=content,
            pages=1,
            metadata={"filename": path.name, "parser": "unstructured"},
        )
