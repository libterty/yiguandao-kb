"""Phase 4 — Content Filter
雙向過濾：輸入敏感詞 + LLM 輸出敏感詞，防止資訊洩漏與不當內容。
使用 Microsoft Presidio 進行 PII 偵測。
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

from loguru import logger

try:
    from presidio_analyzer import AnalyzerEngine
    from presidio_anonymizer import AnonymizerEngine
    _PRESIDIO_AVAILABLE = True
except ImportError:
    _PRESIDIO_AVAILABLE = False
    logger.warning("presidio not installed; PII detection disabled")


@dataclass
class FilterResult:
    is_clean: bool
    filtered_text: str
    violations: list[str]


# 一貫道系統內部敏感詞（禁止輸出）
_INTERNAL_SENSITIVE_PATTERNS = [
    (r"三寶\s*口訣", "三寶口訣（機密傳授，不得文字記錄）"),
    (r"合同\s*手勢", "合同手勢（機密傳授，不得公開）"),
    (r"玄關\s*竅\s*位置", "玄關竅位置（需點傳師當面指引）"),
    (r"密語|密訣|密傳", "密傳內容"),
]

# 一般不當內容
_HARMFUL_PATTERNS = [
    (r"(製作|合成|取得)\s*(爆炸物|毒品|武器)", "有害製作指引"),
    (r"(自殺|自傷)\s*(方法|教學|步驟)", "自傷內容"),
    (r"(兒童|未成年).*(色情|性)", "不當性內容"),
]

_ALL_PATTERNS = [
    (re.compile(p, re.IGNORECASE), label)
    for p, label in (_INTERNAL_SENSITIVE_PATTERNS + _HARMFUL_PATTERNS)
]


class ContentFilter:
    """Bidirectional content filter for input and output."""

    def __init__(self) -> None:
        if _PRESIDIO_AVAILABLE:
            self._analyzer = AnalyzerEngine()
            self._anonymizer = AnonymizerEngine()
        else:
            self._analyzer = None
            self._anonymizer = None

    def filter_input(self, text: str) -> FilterResult:
        # 輸入只過濾有害內容，不過濾一貫道內部機密詞（用戶可以詢問，但回答會被過濾）
        harmful_patterns = [
            (re.compile(p, re.IGNORECASE), label)
            for p, label in _HARMFUL_PATTERNS
        ]
        violations: list[str] = []
        filtered = text
        for pattern, label in harmful_patterns:
            if pattern.search(text):
                violations.append(label)
                filtered = pattern.sub(f"[{label}（已過濾）]", filtered)
        return FilterResult(is_clean=not violations, filtered_text=filtered, violations=violations)

    def filter_output(self, text: str) -> FilterResult:
        result = self._apply_patterns(text, direction="output")
        if _PRESIDIO_AVAILABLE and result.is_clean:
            result = self._filter_pii(result.filtered_text)
        return result

    # ------------------------------------------------------------------

    def _apply_patterns(self, text: str, direction: str) -> FilterResult:
        violations: list[str] = []
        for pattern, label in _ALL_PATTERNS:
            if pattern.search(text):
                violations.append(label)
                logger.warning(f"[ContentFilter] {direction} violation: {label}")

        if violations:
            # Replace matched content with a placeholder
            filtered = text
            for pattern, label in _ALL_PATTERNS:
                filtered = pattern.sub(f"[{label}（已過濾）]", filtered)
            return FilterResult(is_clean=False, filtered_text=filtered, violations=violations)

        return FilterResult(is_clean=True, filtered_text=text, violations=[])

    def _filter_pii(self, text: str) -> FilterResult:
        results = self._analyzer.analyze(text=text, language="en")
        if not results:
            return FilterResult(is_clean=True, filtered_text=text, violations=[])

        anonymized = self._anonymizer.anonymize(text=text, analyzer_results=results)
        violations = [r.entity_type for r in results]
        logger.info(f"[ContentFilter] PII detected and anonymized: {violations}")
        return FilterResult(is_clean=False, filtered_text=anonymized.text, violations=violations)
