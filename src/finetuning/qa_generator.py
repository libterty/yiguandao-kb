"""Phase 3 — QA Dataset Generator
從典籍切片自動生成一貫道專屬 QA 對，用於 Fine-tuning 或 Evaluation。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from langchain.schema import HumanMessage, SystemMessage
from loguru import logger

from ..core.llm_factory import build_llm
from ..ingestion.chunker import Chunk

_QA_GENERATION_PROMPT = """你是一貫道典籍的學術研究者。
請根據以下段落，生成 {num_pairs} 組高品質的問答對，用於訓練 AI 模型。

要求：
1. 問題應模擬真實道親可能提問的方式（可含一貫道專屬術語）
2. 答案應直接基於段落內容，不要添加段落以外的資訊
3. 每組 Q&A 獨立，格式嚴格按照 JSON 陣列輸出
4. 問題類型多樣：定義型、比較型、應用型

【段落內容】
{chunk_content}

請以此 JSON 格式輸出（只輸出 JSON，不要其他文字）：
[
  {{"question": "問題一", "answer": "答案一", "type": "definition"}},
  {{"question": "問題二", "answer": "答案二", "type": "comparison"}}
]"""


class QADatasetGenerator:
    def __init__(self, model: Optional[str] = None) -> None:
        self._llm = build_llm(model=model, temperature=0.7, streaming=False)

    def generate_from_chunks(
        self,
        chunks: list[Chunk],
        num_pairs_per_chunk: int = 3,
        output_path: Optional[Path] = None,
    ) -> list[dict]:
        all_pairs: list[dict] = []

        for i, chunk in enumerate(chunks):
            logger.info(f"Generating QA for chunk {i + 1}/{len(chunks)}")
            try:
                pairs = self._generate_for_chunk(chunk, num_pairs_per_chunk)
                for pair in pairs:
                    pair["source_chunk_id"] = chunk.chunk_id
                    pair["source_file"] = chunk.metadata.get("filename", "")
                all_pairs.extend(pairs)
            except Exception as exc:
                logger.warning(f"Failed to generate QA for chunk {chunk.chunk_id}: {exc}")

        logger.success(f"Generated {len(all_pairs)} QA pairs from {len(chunks)} chunks")

        if output_path:
            output_path = Path(output_path)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(all_pairs, f, ensure_ascii=False, indent=2)
            logger.info(f"QA dataset saved to: {output_path}")

        return all_pairs

    def _generate_for_chunk(self, chunk: Chunk, num_pairs: int) -> list[dict]:
        messages = [
            SystemMessage(content="你是專業的一貫道教育資料集建立者。"),
            HumanMessage(
                content=_QA_GENERATION_PROMPT.format(
                    num_pairs=num_pairs,
                    chunk_content=chunk.content[:2000],
                )
            ),
        ]
        response = self._llm.invoke(messages)
        raw = response.content.strip()

        # Strip markdown code fences if present
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]

        return json.loads(raw)
