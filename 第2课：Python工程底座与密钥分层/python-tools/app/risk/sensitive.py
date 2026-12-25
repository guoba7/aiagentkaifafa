"""Detect sensitive data (API keys, private keys, PII) in text."""

import re
from typing import Any


def _redact(value: str) -> str:
    if len(value) <= 8:
        return "*" * len(value)
    return value[:4] + "*" * (len(value) - 8) + value[-4:]


_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("openai_api_key", re.compile(r"\bsk-[A-Za-z0-9]{20,}\b")),
    ("private_key", re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("jwt_token", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
    ("phone_cn", re.compile(r"\b1[3-9]\d{9}\b")),
    ("id_card_cn", re.compile(r"\b\d{17}[\dXx]\b")),
]


class SensitiveDataDetector:
    def __init__(self, patterns: list[tuple[str, re.Pattern]] | None = None) -> None:
        self.patterns = patterns or _PATTERNS

    def detect(self, text: str) -> list[dict[str, Any]]:
        found: list[dict[str, Any]] = []
        for name, pattern in self.patterns:
            for match in pattern.finditer(text):
                found.append({"type": name, "match": _redact(match.group(0))})
        return found

    def contains_sensitive(self, text: str) -> bool:
        return any(pattern.search(text) for _, pattern in self.patterns)
