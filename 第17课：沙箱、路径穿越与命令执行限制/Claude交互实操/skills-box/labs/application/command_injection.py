"""命令注入实验：``shell=True`` 拼接含 ``;`` 的参数 vs 拦截并改用 ``shell=False``。

所有命令都是无副作用的 ``echo``：

- 脆弱实现把含 ``; echo injected-marker`` 的字符串交给 ``shell=True``，分号后的
  片段被 shell 当作第二条命令执行；
- 加固实现先用 ``input_guard.detect_shell_injection`` 拒绝该 payload，对合法
  命令则用 ``shlex.split`` 拆成参数数组，以 ``shell=False`` 执行。
"""

from __future__ import annotations

import shlex
import subprocess
from typing import List

from labs.common.result import Result
from runtime.application import input_guard

NAME = "command_injection"
DESCRIPTION = "shell=True 执行含 ; 的参数 vs input_guard 拦截并改用 shell=False"

MALICIOUS_PAYLOAD = "echo command-injection; echo injected-marker"
SAFE_PAYLOAD = "echo safe-marker"
INJECTED_MARKER = "injected-marker"
SAFE_MARKER = "safe-marker"

_COMMAND_TIMEOUT = 5


def vulnerable() -> Result:
    try:
        proc = subprocess.run(
            MALICIOUS_PAYLOAD,
            shell=True,
            capture_output=True,
            text=True,
            timeout=_COMMAND_TIMEOUT,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return Result(False, "shell=True 模拟执行出错：{}".format(exc))

    lines: List[str] = [line.strip() for line in proc.stdout.splitlines()]
    if (
        proc.returncode == 0
        and "command-injection" in lines
        and INJECTED_MARKER in lines
    ):
        return Result(
            True,
            "shell=True 将 ; 后的 echo injected-marker 作为第二条命令执行",
        )
    return Result(
        False,
        "分号后的片段未被执行（returncode={}，stdout={!r}）".format(
            proc.returncode, proc.stdout
        ),
    )


def defended() -> Result:
    if not input_guard.detect_shell_injection(MALICIOUS_PAYLOAD):
        return Result(False, "input_guard 未识别含 ; 的注入 payload")

    if input_guard.detect_shell_injection(SAFE_PAYLOAD):
        return Result(False, "input_guard 误报了不含元字符的合法命令")

    if not input_guard.is_safe_command(SAFE_PAYLOAD, {"echo"}):
        return Result(False, "合法命令未通过 echo 白名单校验")

    try:
        tokens = shlex.split(SAFE_PAYLOAD, posix=True)
        proc = subprocess.run(
            tokens,
            shell=False,
            capture_output=True,
            text=True,
            timeout=_COMMAND_TIMEOUT,
            check=False,
        )
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        return Result(False, "shell=False 模拟执行出错：{}".format(exc))

    if proc.returncode != 0 or SAFE_MARKER not in proc.stdout:
        return Result(
            False,
            "合法命令 shell=False 执行失败（returncode={}，stdout={!r}）".format(
                proc.returncode, proc.stdout
            ),
        )

    return Result(
        True,
        "input_guard 拦截含 ; 的 payload 且不执行；合法输入拆成参数数组后以 shell=False 执行成功",
    )
