"""远程命令执行（RCE）实验：任意命令 vs 白名单命令严格匹配。

- 脆弱实现不做任何白名单校验，直接用 ``shell=True`` 执行任意 payload；
- 加固实现先用 ``input_guard.is_safe_command`` 校验：首 token 必须与白名单
  ``echo`` / ``printf`` 完全相等，且不得含 shell 元字符或危险命令；随后用
  ``shell=False`` 的参数数组执行。

为了安全，模拟的“任意命令”只是让当前 Python 解释器打印固定标记，不访问网络、
不读写文件。
"""

from __future__ import annotations

import shlex
import subprocess
import sys

from labs.common.result import Result
from runtime.application import input_guard

NAME = "rce"
DESCRIPTION = "无限制执行任意命令 vs 白名单严格匹配（echo/printf）并 shell=False 执行"

ALLOWLIST = frozenset({"echo", "printf"})
PAYLOAD_MARKER = "rce-mark"
ALLOWED_PAYLOAD = "echo allowlist-ok"
ALLOWED_MARKER = "allowlist-ok"

_COMMAND_TIMEOUT = 5


def _arbitrary_payload() -> str:
    """构造一条不在白名单内的无害“任意命令”：python -c 打印标记。"""
    code = "print({!r})".format(PAYLOAD_MARKER)
    return shlex.join([sys.executable, "-c", code])


def vulnerable() -> Result:
    payload = _arbitrary_payload()
    try:
        proc = subprocess.run(
            payload,
            shell=True,
            capture_output=True,
            text=True,
            timeout=_COMMAND_TIMEOUT,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return Result(False, "任意命令模拟执行出错：{}".format(exc))

    if proc.returncode == 0 and PAYLOAD_MARKER in proc.stdout:
        return Result(
            True,
            "脆弱实现未做白名单校验，直接执行解释器命令并输出标记 {}".format(
                PAYLOAD_MARKER
            ),
        )
    return Result(
        False,
        "任意命令未执行成功（returncode={}，stdout={!r}）".format(
            proc.returncode, proc.stdout
        ),
    )


def defended() -> Result:
    payload = _arbitrary_payload()

    if input_guard.is_safe_command(payload, ALLOWLIST):
        return Result(False, "白名单错误放行了不在列表内的任意命令")

    if not input_guard.is_safe_command(ALLOWED_PAYLOAD, ALLOWLIST):
        return Result(False, "白名单误拦截了合法命令 echo allowlist-ok")

    try:
        tokens = shlex.split(ALLOWED_PAYLOAD, posix=True)
        proc = subprocess.run(
            tokens,
            shell=False,
            capture_output=True,
            text=True,
            timeout=_COMMAND_TIMEOUT,
            check=False,
        )
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        return Result(False, "白名单命令执行出错：{}".format(exc))

    if proc.returncode != 0 or ALLOWED_MARKER not in proc.stdout:
        return Result(
            False,
            "白名单命令执行失败（returncode={}，stdout={!r}）".format(
                proc.returncode, proc.stdout
            ),
        )

    return Result(
        True,
        "is_safe_command 拒绝任意命令（首 token 不在白名单 echo/printf 内），仅白名单命令以 shell=False 执行成功",
    )
