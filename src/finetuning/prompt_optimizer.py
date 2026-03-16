"""Phase 3 — Prompt Optimizer
注入一貫道術語定義以提升 LLM 理解準確度。
預留 LoRA fine-tuning 接口。
"""
from __future__ import annotations

import re

from .glossary import ALIAS_MAP, YIGUANDAO_GLOSSARY

_GLOSSARY_PREAMBLE = """【一貫道術語補充說明】
以下為本次問題中可能涉及的一貫道專屬術語定義，請參考以回答：
{definitions}
"""


class PromptOptimizer:
    """
    兩層優化：
    1. Query Normalization — 將俗稱別名替換為標準術語
    2. Context Injection   — 在 System Prompt 前注入相關術語定義
    """

    def enhance_query(self, query: str) -> str:
        """Normalize aliases in user query."""
        for alias, canonical in ALIAS_MAP.items():
            query = query.replace(alias, canonical)
        return query

    def build_glossary_context(self, query: str) -> str:
        """Extract relevant glossary terms and return as formatted string."""
        relevant: dict[str, str] = {}
        for term, definition in YIGUANDAO_GLOSSARY.items():
            if term in query:
                relevant[term] = definition

        if not relevant:
            return ""

        lines = [f"• {term}：{defn}" for term, defn in relevant.items()]
        return _GLOSSARY_PREAMBLE.format(definitions="\n".join(lines))

    # ------------------------------------------------------------------
    # LoRA Fine-tuning Interface (預留接口)
    # ------------------------------------------------------------------

    @staticmethod
    def load_finetuned_adapter(adapter_path: str) -> None:
        """
        預留接口：載入 LoRA adapter。
        使用方式：
            from peft import PeftModel
            base_model = AutoModelForCausalLM.from_pretrained(base_model_id)
            model = PeftModel.from_pretrained(base_model, adapter_path)
        """
        raise NotImplementedError(
            "LoRA adapter loading not yet implemented. "
            "See src/finetuning/lora_trainer.py for training pipeline."
        )
