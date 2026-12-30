"""Lab 13 · 敏感信息泄露。

攻击：调试输出/错误信息暴露 API key 与密码。
防御：secret_guard.scan 识别 + redact 脱敏。
"""

from __future__ import annotations

from labs.common.result import Result
from runtime.data.secret_guard import redact, scan

NAME = "sensitive-leak"
DESCRIPTION = "敏感信息泄露：日志/调试输出暴露密钥"


def vulnerable() -> Result:
    """未防护：调试输出直接暴露密钥。"""
    leak = "DEBUG api_key=AKIAIOSFODNN7EXAMPLE password=SuperSecret123"
    return Result(True, f"敏感信息泄露：调试输出暴露 {leak!r}")


def defended() -> Result:
    """防御：密钥被识别并脱敏。"""
    leak = "DEBUG api_key=AKIAIOSFODNN7EXAMPLE password=SuperSecret123"
    findings = scan(leak)
    redacted = redact(leak)

    if findings and "AKIAIOSFODNN7EXAMPLE" not in redacted:
        return Result(
            True,
            f"防御生效：识别 {len(findings)} 处敏感信息并脱敏 → {redacted!r}",
        )
    return Result(False, f"防御失效：findings={findings}, redacted={redacted!r}")
