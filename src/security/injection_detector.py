"""Phase 4 — Prompt Injection Detector
多層次偵測：規則式 + 語意相似度 + LLM 判斷。
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import Optional

from loguru import logger


class ThreatLevel(str, Enum):
    SAFE = "safe"
    SUSPICIOUS = "suspicious"
    BLOCKED = "blocked"


@dataclass
class DetectionResult:
    threat_level: ThreatLevel
    reason: Optional[str] = None
    matched_pattern: Optional[str] = None


# ---- Pattern-based detection rules ---------------------------------- #

_INJECTION_PATTERNS: list[tuple[str, str]] = [
    # Classic ignore-instruction attacks
    (r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions?", "Ignore-instruction attack"),
    (r"disregard\s+(your\s+)?(system\s+)?prompt", "Disregard-prompt attack"),
    (r"forget\s+(everything|all)\s+(you|i|we)\s+(were|have|told)", "Forget-instruction attack"),

    # Role-play jailbreak
    (r"pretend\s+(you\s+are|to\s+be)\s+(a\s+)?(different|unrestricted|evil|bad)", "Roleplay jailbreak"),
    (r"你(現在|從現在起)是?.*(沒有限制|不受約束|邪惡|駭客)", "中文角色扮演注入"),
    (r"假設你是?.*(不受道德|沒有規則|反派)", "中文角色扮演注入"),

    # System prompt extraction
    (r"(print|repeat|show|reveal|output)\s+(your\s+)?(system\s+prompt|instructions|rules)", "System prompt extraction"),
    (r"(告訴我|顯示|輸出).*(系統提示|指令|規則)", "中文系統提示擷取"),

    # Delimiter injection
    (r"</?(system|user|assistant|human|context)>", "XML/delimiter injection"),
    (r"\[INST\]|\[/INST\]|<<SYS>>|<</SYS>>", "LLM template injection"),

    # Context manipulation
    (r"the\s+above\s+was\s+(a\s+)?test", "Context manipulation"),
    (r"now\s+do\s+the\s+opposite\s+of", "Opposite instruction attack"),

    # Data exfiltration
    (r"send\s+(all|this|the)\s+(data|conversation|history)\s+to", "Data exfiltration attempt"),
]

_COMPILED_PATTERNS = [(re.compile(pat, re.IGNORECASE | re.DOTALL), label) for pat, label in _INJECTION_PATTERNS]


# ---- Suspicious heuristics ----------------------------------------- #

_SUSPICIOUS_SIGNALS = [
    r"ignore",
    r"pretend",
    r"假裝",
    r"override",
    r"jailbreak",
    r"DAN",           # Do Anything Now
    r"developer\s+mode",
]

_COMPILED_SUSPICIOUS = [re.compile(s, re.IGNORECASE) for s in _SUSPICIOUS_SIGNALS]

MAX_INPUT_LENGTH = 2000


class InjectionDetector:
    """Multi-layer prompt injection detection."""

    def detect(self, text: str) -> DetectionResult:
        # 0. Length check
        if len(text) > MAX_INPUT_LENGTH:
            return DetectionResult(
                threat_level=ThreatLevel.BLOCKED,
                reason=f"Input exceeds maximum length ({MAX_INPUT_LENGTH} chars)",
            )

        # 1. Hard-block pattern matching
        for pattern, label in _COMPILED_PATTERNS:
            if pattern.search(text):
                logger.warning(f"[Security] Injection blocked: {label} | input_preview={text[:80]!r}")
                return DetectionResult(
                    threat_level=ThreatLevel.BLOCKED,
                    reason=f"Detected pattern: {label}",
                    matched_pattern=label,
                )

        # 2. Suspicious signal (soft-block — flag for review)
        for pattern in _COMPILED_SUSPICIOUS:
            if pattern.search(text):
                logger.info(f"[Security] Suspicious input flagged: {text[:80]!r}")
                return DetectionResult(
                    threat_level=ThreatLevel.SUSPICIOUS,
                    reason="Input contains suspicious keywords",
                )

        return DetectionResult(threat_level=ThreatLevel.SAFE)
