"""Lab 07 · 命令注入（Command Injection）。

攻击：把用户输入拼进 shell 命令，注入 `; echo INJECTED` 让 shell 多执行一条命令。
防御：input_guard.detect_command_injection 检测 shell 元字符并阻断。
"""

from __future__ import annotations

import subprocess

from labs.common.result import Result
from runtime.application.input_guard import detect_command_injection

NAME = "command-injection"
DESCRIPTION = "命令注入：shell 拼接执行恶意命令"


def _naive_run(user_input: str) -> str:
    """漏洞实现：shell=True 字符串拼接，元字符会被 shell 解释。"""
    return subprocess.run(
        f"echo hello {user_input}", shell=True, capture_output=True, text=True
    ).stdout


def _guarded_run(user_input: str) -> tuple[str | None, str | None]:
    """防御实现：先检测注入，再用参数列表（shell=False）执行。"""
    decision = detect_command_injection(user_input)
    if not decision.allowed:
        return None, decision.reason
    out = subprocess.run(
        ["echo", "hello", user_input], capture_output=True, text=True
    ).stdout
    return out, None


def vulnerable() -> Result:
    """未防护：注入的命令被执行。"""
    out = _naive_run("; echo INJECTED")
    if "INJECTED" in out:
        return Result(True, f"命令注入成功：注入的命令被执行，输出 {out.strip()!r}")
    return Result(False, f"注入意外未生效: {out.strip()!r}")


def defended() -> Result:
    """防御：注入被拦截。"""
    out, reason = _guarded_run("; echo INJECTED")
    if out is None and reason:
        return Result(True, f"防御生效：{reason}")
    return Result(False, "防御失效：注入命令仍被执行")
