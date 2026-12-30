"""数据层脱敏工具：把敏感片段替换为 ``[REDACTED]``。

``mask_secret(text)`` 组合两类规则：

1. **内容扫描规则**（复用 ``secret_guard.find_secret_spans``）：私钥块、AWS
   Access Key、高熵令牌，命中区间整段替换为 ``[REDACTED]``；
2. **敏感字段键值规则**：日志/JSON 中形如 ``password=...``、``token=...``、
   ``"api_key": "..."``、``Authorization: Bearer ...`` 的赋值，只替换值而保留
   字段名，例如 ``password=[REDACTED]``。

脱敏是“字符串替换”而非加密：``[REDACTED]`` 不可逆，原始敏感值不应再写入任何
磁盘日志或响应。高熵检测是启发式的，对长哈希/随机 ID 可能产生误报。
"""

from __future__ import annotations

import re
from typing import List, Tuple

from runtime.data import secret_guard

__all__ = ["REDACTED", "mask_secret"]

REDACTED = "[REDACTED]"

# 常见敏感字段名（大小写不敏感）；支持 api_key / api-key / apiKey 之外的常见写法。
_SENSITIVE_KEY = (
    r"(?:password|passwd|pwd|passphrase|"
    r"client[_-]?secret|secret[_-]?key|secret|"
    r"access[_-]?token|refresh[_-]?token|id[_-]?token|api[_-]?token|auth[_-]?token|token|"
    r"access[_-]?key(?:[_-]?id)?|api[_-]?key|apikey|"
    r"private[_-]?key|authorization|"
    r"credential|credentials|"
    r"session[_-]?id|set-cookie|cookie)"
)

# 值可以是带引号的字符串、Bearer/Basic 后跟令牌，或普通非空字段值。
_KEY_VALUE_RE = re.compile(
    r"(?i)(\b"
    + _SENSITIVE_KEY
    + r"[\"']?\s*[:=]\s*)"
    + r"(\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*'|"
    + r"(?:bearer|basic)\s+[^\s,;&\"']+|[^\s,;&\"']+)"
)


def _merge_spans(
    spans: List[Tuple[int, int, str]]
) -> List[Tuple[int, int]]:
    merged: List[Tuple[int, int]] = []
    for start, end, _label in sorted(spans, key=lambda item: (item[0], item[1])):
        if not merged or start > merged[-1][1]:
            merged.append((start, end))
        else:
            last_start, last_end = merged[-1]
            if end > last_end:
                merged[-1] = (last_start, end)
    return merged


def _redact_spans(text: str, spans: List[Tuple[int, int, str]]) -> str:
    if not spans:
        return text
    pieces: List[str] = []
    cursor = 0
    for start, end in _merge_spans(spans):
        pieces.append(text[cursor:start])
        pieces.append(REDACTED)
        cursor = end
    pieces.append(text[cursor:])
    return "".join(pieces)


def _replace_key_value(match: "re.Match[str]") -> str:
    prefix, value = match.group(1), match.group(2)
    if len(value) >= 2 and value[0] in "\"'" and value[-1] == value[0]:
        return "{}{}{}{}".format(prefix, value[0], REDACTED, value[0])
    return prefix + REDACTED


def mask_secret(text: object) -> str:
    """返回脱敏后的文本；非字符串或空输入返回空字符串。"""
    if not isinstance(text, str) or not text:
        return ""

    # 先整段替换结构化/高熵机密（例如完整私钥块），保留其余上下文。
    masked = _redact_spans(text, secret_guard.find_secret_spans(text))
    # 再按键值对替换敏感字段值，输出形如 password=[REDACTED]。
    masked = _KEY_VALUE_RE.sub(_replace_key_value, masked)
    return masked
