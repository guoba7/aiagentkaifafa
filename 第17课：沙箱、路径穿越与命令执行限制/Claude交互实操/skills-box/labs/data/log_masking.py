"""日志脱敏实验：明文记录合成口令/令牌 vs ``masker`` 脱敏后再落盘。

日志中的口令与令牌均为**合成假数据**，不涉及任何真实账户或凭据。日志文件只
写入项目 ``runtime/`` 下的临时目录，实验结束即清理。

- ``vulnerable`` 直接把含明文口令与令牌的登录日志写入磁盘；
- ``defended`` 先调用 ``mask_secret``（内容扫描 + 敏感字段键值脱敏），确认不含
  明文后再落盘，并要求日志中保留 ``password=[REDACTED]`` / ``token=[REDACTED]``。
"""

from __future__ import annotations

import tempfile
from pathlib import Path

from labs.common.result import Result
from runtime.data import masker, secret_guard

NAME = "log_masking"
DESCRIPTION = "明文记录合成口令与令牌到 auth.log vs masker 脱敏为 [REDACTED] 后再落盘"

RUNTIME_DIR = Path(__file__).resolve().parents[2] / "runtime"

# 合成假凭据：口令长度故意低于高熵扫描阈值，用来验证键值脱敏同样生效。
FAKE_PASSWORD = "FakePassw0rd!2024"
FAKE_TOKEN = "tok_fake_5f3a9c2e7b1d4a6f8c0e"


def _build_log_line() -> str:
    return (
        "2026-01-01T00:00:00Z level=INFO user=alice action=login "
        "password={} token={}\n".format(FAKE_PASSWORD, FAKE_TOKEN)
    )


def vulnerable() -> Result:
    with tempfile.TemporaryDirectory(
        prefix="lab_log_masking_", dir=str(RUNTIME_DIR)
    ) as raw:
        log_path = Path(raw) / "auth.log"
        # 脆弱实现：未脱敏直接落盘。
        log_path.write_text(_build_log_line(), encoding="utf-8")
        written = log_path.read_text(encoding="utf-8")

        if FAKE_PASSWORD in written and FAKE_TOKEN in written:
            return Result(
                True,
                "登录日志未脱敏即落盘：合成假口令与假令牌均可在 auth.log 中明文读取",
            )
        return Result(False, "明文日志未按预期写入，攻击未复现")


def defended() -> Result:
    raw_log = _build_log_line()
    sanitized = masker.mask_secret(raw_log)

    if masker.REDACTED not in sanitized:
        return Result(False, "masker 未输出 [REDACTED] 标记")
    if FAKE_PASSWORD in sanitized or FAKE_TOKEN in sanitized:
        return Result(False, "masker 输出中仍残留合成明文口令或令牌")

    with tempfile.TemporaryDirectory(
        prefix="lab_log_masking_", dir=str(RUNTIME_DIR)
    ) as raw:
        log_path = Path(raw) / "auth.log"
        # 加固实现：脱敏后的文本才允许落盘。
        log_path.write_text(sanitized, encoding="utf-8")
        written = log_path.read_text(encoding="utf-8")

    if FAKE_PASSWORD in written or FAKE_TOKEN in written:
        return Result(False, "写入磁盘的日志仍包含合成明文口令或令牌")
    if "password=[REDACTED]" not in written or "token=[REDACTED]" not in written:
        return Result(False, "脱敏后的日志未同时保留 password= 与 token= 的 [REDACTED] 字段")

    residual = secret_guard.scan_secret_content(written)
    if residual:
        return Result(
            False, "落盘日志仍命中敏感内容规则：{}".format("、".join(residual))
        )

    return Result(
        True,
        "masker 在落盘前将 password 与 token 替换为 [REDACTED]；auth.log 中不存在合成明文口令或令牌",
    )
