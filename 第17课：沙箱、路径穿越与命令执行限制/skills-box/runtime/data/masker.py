"""敏感数据脱敏。

实现流程：

    mask(text)
      └─ 依次用各规则（手机号/卡号/邮箱/身份证/密钥）匹配
          命中 → 保留首尾若干位，中间替换为 *
          未命中 → 原样保留

原则：
- 输出/日志统一走 mask()，杜绝原始敏感值落地。
- 「保留首尾、掩盖中间」在可用性与隐私之间取平衡。
"""

from __future__ import annotations

import re

# 各类型敏感数据的脱敏规则（正则 + 掩码函数）
_RULES: list[tuple[re.Pattern, callable]] = []


def _register(pattern: str):
    def deco(fn):
        _RULES.append((re.compile(pattern), fn))
        return fn
    return deco


@_register(r"\b1[3-9]\d{9}\b")
def _mask_phone(m: re.Match) -> str:
    s = m.group()
    return s[:3] + "****" + s[-4:]


@_register(r"\b(?:\d[ -]?){13,19}\b")
def _mask_card(m: re.Match) -> str:
    digits = re.sub(r"\D", "", m.group())
    if 13 <= len(digits) <= 19:
        return "**** **** **** " + digits[-4:]
    return m.group()


@_register(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
def _mask_email(m: re.Match) -> str:
    s = m.group()
    local, _, domain = s.partition("@")
    return (local[:1] + "***@" + domain) if local else s


@_register(r"\b\d{15}(?:\d{2}[\dXx])?\b")
def _mask_idcard(m: re.Match) -> str:
    s = m.group()
    return s[:4] + "**********" + s[-4:]


@_register(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b")
def _mask_aws_key(m: re.Match) -> str:
    return m.group()[:4] + "****" + m.group()[-4:]


def mask(text: str) -> str:
    """对文本中的敏感数据做脱敏处理。"""
    for pattern, fn in _RULES:
        text = pattern.sub(fn, text)
    return text
