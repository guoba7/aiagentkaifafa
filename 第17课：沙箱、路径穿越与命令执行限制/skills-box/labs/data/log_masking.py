"""Lab 14 · 日志脱敏。

攻击：日志里记录了手机号、邮箱、卡号等 PII。
防御：masker.mask 在日志落地前做脱敏。
"""

from __future__ import annotations

from labs.common.result import Result
from runtime.data.masker import mask

NAME = "log-masking"
DESCRIPTION = "日志脱敏：PII（手机号/邮箱/卡号）被掩盖"


def vulnerable() -> Result:
    """未防护：日志直接记录 PII。"""
    log = "用户 13812345678 邮箱 alice@example.com 卡号 4111111111111111 下单"
    return Result(True, f"日志泄露 PII：{log!r}")


def defended() -> Result:
    """防御：PII 被脱敏。"""
    log = "用户 13812345678 邮箱 alice@example.com 卡号 4111111111111111 下单"
    masked = mask(log)

    leaked = any(
        token in masked
        for token in ("13812345678", "alice@example.com", "4111111111111111")
    )
    if not leaked:
        return Result(True, f"防御生效：PII 已脱敏 → {masked!r}")
    return Result(False, f"防御失效：仍有 PII 未脱敏 → {masked!r}")
