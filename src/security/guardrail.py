"""Phase 4 — Security Guardrail
統一安全檢查入口，整合 InjectionDetector + ContentFilter。
"""
from __future__ import annotations

from dataclasses import dataclass

from loguru import logger

from .content_filter import ContentFilter
from .injection_detector import InjectionDetector, ThreatLevel


class SecurityError(Exception):
    """Raised when a request is blocked by the security layer."""


@dataclass
class GuardrailResult:
    safe: bool
    cleaned_input: str
    cleaned_output: str
    audit_events: list[str]


class SecurityGuardrail:
    """Single entry point for all security checks."""

    def __init__(self) -> None:
        self._injection = InjectionDetector()
        self._filter = ContentFilter()

    def check_input(self, user_input: str) -> str:
        """Validate and clean user input. Raises SecurityError if blocked."""
        events: list[str] = []

        # 1. Injection detection
        detection = self._injection.detect(user_input)
        if detection.threat_level == ThreatLevel.BLOCKED:
            logger.warning(f"[Guardrail] Input BLOCKED: {detection.reason}")
            raise SecurityError(f"您的提問包含不允許的內容：{detection.reason}")

        if detection.threat_level == ThreatLevel.SUSPICIOUS:
            events.append(f"suspicious_input: {detection.reason}")
            logger.info(f"[Guardrail] Suspicious input logged for review")

        # 2. Content filter
        filter_result = self._filter.filter_input(user_input)
        if not filter_result.is_clean:
            logger.warning(f"[Guardrail] Input filtered: {filter_result.violations}")
            raise SecurityError("您的提問包含不允許的敏感內容，請修改後再試。")

        return filter_result.filtered_text

    def sanitize_output(self, llm_output: str) -> str:
        """Filter LLM output before returning to user."""
        result = self._filter.filter_output(llm_output)
        if not result.is_clean:
            logger.warning(f"[Guardrail] Output filtered: {result.violations}")
        return result.filtered_text
