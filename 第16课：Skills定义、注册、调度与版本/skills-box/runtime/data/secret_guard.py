"""密钥/敏感信息泄露防护。

实现流程：

    scan(text)
      ├─ 正则匹配已知密钥模式（AWS / GitHub / Bearer / 私钥头 / 密码赋值）
      ├─ 高熵长字符串检测（base64/hex 随机密钥的统计特征）
      └─ 返回命中清单（类型 + 位置）

    redact(text)
      └─ 把命中的敏感片段替换为 [REDACTED]

用途：在日志落地 / 输出返回前调用，防止密钥、token、密码外泄。
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

# 已知密钥/敏感模式
_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("aws_access_key", re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b")),
    ("github_token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b")),
    ("bearer_token", re.compile(r"\bBearer\s+[A-Za-z0-9\-._~+/]{20,}\b", re.I)),
    ("private_key", re.compile(r"-----BEGIN (?:RSA|EC|OPENSSH|DSA) PRIVATE KEY-----")),
    ("password_assignment", re.compile(r"(?i)\b(?:password|passwd|pwd)\s*[:=]\s*\S+")),
]


@dataclass
class Finding:
    kind: str
    snippet: str  # 仅保留少量首尾用于定位，不暴露完整值


def _shannon_entropy(s: str) -> float:
    """香农熵：衡量字符串随机性，辅助识别高熵密钥。"""
    if not s:
        return 0.0
    freq = {}
    for c in s:
        freq[c] = freq.get(c, 0) + 1
    n = len(s)
    return -sum((v / n) * math.log2(v / n) for v in freq.values())


def _find_high_entropy(text: str, threshold: float = 4.2, min_len: int = 24) -> list[str]:
    """找出高熵的连续字母数字串（疑似随机密钥）。"""
    tokens = re.findall(r"[A-Za-z0-9+/=_\-]{24,}", text)
    hits = []
    for tok in tokens:
        # 排除纯数字/日期/常见词，只看高熵字符串
        if _shannon_entropy(tok) >= threshold:
            hits.append(tok)
    return hits


def scan(text: str) -> list[Finding]:
    """扫描文本中的密钥/敏感信息，返回命中清单。"""
    findings: list[Finding] = []
    for kind, pattern in _PATTERNS:
        for m in pattern.finditer(text):
            val = m.group()
            snippet = (val[:6] + "…" + val[-4:]) if len(val) > 12 else "***"
            findings.append(Finding(kind, snippet))

    for tok in _find_high_entropy(text):
        findings.append(Finding("high_entropy_secret", tok[:6] + "…" + tok[-4:]))

    return findings


def redact(text: str) -> str:
    """把命中的敏感片段替换为 [REDACTED]。"""
    for kind, pattern in _PATTERNS:
        text = pattern.sub("[REDACTED]", text)
    for tok in _find_high_entropy(text):
        text = text.replace(tok, "[REDACTED]")
    return text
