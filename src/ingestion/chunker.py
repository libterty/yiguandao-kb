"""Phase 1 — Smart Chunker
策略：語意段落優先 → 固定 Token 大小 fallback，保留一貫道章節結構。
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

import tiktoken
from langchain.text_splitter import RecursiveCharacterTextSplitter
from loguru import logger

from .pdf_parser import ParsedDocument


@dataclass
class Chunk:
    chunk_id: str
    doc_hash: str
    source: str
    content: str
    page_hint: Optional[int] = None
    section: str = ""
    token_count: int = 0
    metadata: dict = field(default_factory=dict)


# 一貫道典籍常見章節分隔標記
_YIGUANDAO_SEPARATORS = [
    r"\n第[一二三四五六七八九十百千]+章",   # 第X章
    r"\n第[一二三四五六七八九十百千]+節",   # 第X節
    r"\n[（(]\d+[)）]",                    # (1) 條目
    r"\n\d+\.",                            # 1. 條目
    r"\n[•·●]\s",                          # bullet points
    "\n\n\n",
    "\n\n",
    "\n",
    " ",
    "",
]


class SmartChunker:
    """
    先嘗試依語意邊界切割（章節、段落），
    再以 Token 上限保證每塊不超過 max_tokens。
    chunk_overlap 確保上下文連貫。
    """

    def __init__(
        self,
        max_tokens: int = 512,
        chunk_overlap: int = 64,
        model_encoding: str = "cl100k_base",
    ) -> None:
        self.max_tokens = max_tokens
        self.chunk_overlap = chunk_overlap
        self._enc = tiktoken.get_encoding(model_encoding)
        self._splitter = RecursiveCharacterTextSplitter(
            separators=_YIGUANDAO_SEPARATORS,
            chunk_size=max_tokens * 4,   # rough char estimate
            chunk_overlap=chunk_overlap * 4,
            length_function=self._token_len,
            is_separator_regex=True,
        )

    def chunk(self, doc: ParsedDocument) -> list[Chunk]:
        raw_chunks = self._splitter.split_text(doc.content)
        chunks: list[Chunk] = []
        for idx, text in enumerate(raw_chunks):
            if not text.strip():
                continue
            chunk_id = f"{doc.doc_hash}-{idx:04d}"
            chunks.append(
                Chunk(
                    chunk_id=chunk_id,
                    doc_hash=doc.doc_hash,
                    source=doc.source,
                    content=text.strip(),
                    section=self._extract_section(text),
                    token_count=self._token_len(text),
                    metadata={
                        "filename": doc.metadata.get("filename", ""),
                        "chunk_index": idx,
                        "total_chunks": len(raw_chunks),
                    },
                )
            )
        logger.info(f"Chunked '{doc.metadata.get('filename')}' → {len(chunks)} chunks")
        return chunks

    # ------------------------------------------------------------------

    def _token_len(self, text: str) -> int:
        return len(self._enc.encode(text))

    @staticmethod
    def _extract_section(text: str) -> str:
        m = re.search(r"第[一二三四五六七八九十百千\d]+[章節]", text[:100])
        return m.group(0) if m else ""
