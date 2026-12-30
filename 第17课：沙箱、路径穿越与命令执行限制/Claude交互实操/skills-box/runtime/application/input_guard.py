"""应用层输入与命令白名单守卫。

提供两个原语：

- ``detect_shell_injection(text)``：保守的静态检测。文本中出现 shell 元字符
  （``;``、``|``、``&``、反引号、``$``（含 ``$()`` / ``${}`` 命令替换与变量
  展开）、``>``、``<``、换行、回车、NUL）或危险命令（``sudo``、``rm -rf``、
  ``dd``、``chmod``、``chown`` 等）时返回 ``True``，否则返回 ``False``。
  检测基于文本而非完整 shell 语法，即使元字符位于引号内也会保守拒绝。
- ``is_safe_command(cmd, allowlist)``：在 ``detect_shell_injection`` 的基础上，
  要求命令的第一个 token（可执行文件）与 ``allowlist`` 中的某项**完全相等**。
  支持命令字符串或参数数组（``Sequence[str]``）；不做 basename、前缀、子串
  或大小写模糊匹配，``allowlist`` 本身也必须是明确的命令名/路径列表。

设计原则：先拒绝 shell 元字符与危险命令，再做严格白名单；任何解析失败
（引号不闭合、空命令、类型错误）都返回不安全。
"""

from __future__ import annotations

import re
import shlex
from typing import Iterable, List, Optional, Sequence, Tuple, Union

__all__ = [
    "SHELL_METACHARACTERS",
    "DANGEROUS_COMMANDS",
    "detect_shell_injection",
    "is_safe_command",
]

# `$` 覆盖 `$()`、`${}`、`$VAR` 等所有 shell 展开形式。
SHELL_METACHARACTERS: Tuple[str, ...] = (
    ";",
    "|",
    "&",
    "`",
    "$",
    ">",
    "<",
    "\n",
    "\r",
    "\x00",
)

# 高风险命令：提权、权限修改、磁盘/文件系统操作、账户与内核模块操作。
# `rm` 仅在带 -r/-f 类危险参数时单独判定。
DANGEROUS_COMMANDS: Tuple[str, ...] = (
    "sudo",
    "sudoedit",
    "su",
    "doas",
    "dd",
    "chmod",
    "chown",
    "chgrp",
    "mkfs",
    "mount",
    "umount",
    "shutdown",
    "reboot",
    "halt",
    "poweroff",
    "passwd",
    "useradd",
    "userdel",
    "usermod",
    "visudo",
    "insmod",
    "modprobe",
)

_DANGEROUS_COMMAND_RE = re.compile(
    r"\b(?:{})\b".format("|".join(DANGEROUS_COMMANDS)),
    re.IGNORECASE,
)

# 匹配一条 rm 命令的参数片段（遇到 shell 分隔符即停止）。
_RM_COMMAND_RE = re.compile(r"\brm\b([^\n\r;&|`]*)", re.IGNORECASE)

# 参数中出现含 r 或 f 的短选项，或 --recursive / --force 时视为危险。
_RM_DANGEROUS_FLAG_RE = re.compile(
    r"(?:^|\s)(?:-[A-Za-z]*[rf][A-Za-z]*|--recursive|--force)(?=\s|$)",
    re.IGNORECASE,
)


def _find_issues(text: str) -> List[str]:
    """收集命中的元字符与危险命令，供检测与调试使用。"""
    issues: List[str] = []
    for char in SHELL_METACHARACTERS:
        if char in text:
            issues.append("shell 元字符 {!r}".format(char))

    match = _DANGEROUS_COMMAND_RE.search(text)
    if match:
        issues.append("危险命令 {}".format(match.group(0).lower()))

    for match in _RM_COMMAND_RE.finditer(text):
        if _RM_DANGEROUS_FLAG_RE.search(match.group(1)):
            issues.append("危险命令 rm -rf")
            break

    return issues


def detect_shell_injection(text: str) -> bool:
    """检测 ``text`` 是否包含 shell 元字符或危险命令。

    返回 ``True`` 表示发现风险（应拒绝）；``False`` 表示未命中规则。非字符串
    输入按不安全处理。
    """
    if not isinstance(text, str):
        return True
    return bool(_find_issues(text))


def _tokenize_command(
    cmd: Union[str, Sequence[str]],
) -> Optional[List[str]]:
    """把命令解析为 token 列表；任何不安全或不可解析的输入返回 None。"""
    if isinstance(cmd, str):
        if not cmd.strip():
            return None
        if detect_shell_injection(cmd):
            return None
        try:
            tokens = shlex.split(cmd, posix=True)
        except ValueError:
            return None
        return tokens or None

    if cmd is None or isinstance(cmd, (bytes, bytearray)):
        return None
    try:
        tokens = list(cmd)
    except TypeError:
        return None

    if not tokens or not all(isinstance(token, str) for token in tokens):
        return None
    if not tokens[0]:
        return None

    # shell=False 下参数是字面量，但按白名单策略仍保守拒绝元字符/危险片段。
    if detect_shell_injection(" ".join(tokens)):
        return None
    return tokens


def _build_allowlist(allowlist: Iterable[str]) -> set:
    """把白名单规范为字符串集合；非法输入得到空集合（默认拒绝）。"""
    if allowlist is None:
        return set()
    if isinstance(allowlist, str):
        return {allowlist} if allowlist else set()
    try:
        return {
            entry for entry in allowlist if isinstance(entry, str) and entry
        }
    except TypeError:
        return set()


def is_safe_command(
    cmd: Union[str, Sequence[str]],
    allowlist: Iterable[str],
) -> bool:
    """仅当命令通过元字符/危险命令检测且可执行文件严格命中白名单时返回 True。

    ``allowlist`` 的元素是允许运行的可执行文件名或完整路径。命令的第一个
    token 必须与其中某一项逐字符相等：``echo`` 不会匹配 ``echoes``，也不会
    匹配 ``/bin/echo``（除非白名单显式写明 ``/bin/echo``）。参数不参与白名单
    匹配。
    """
    tokens = _tokenize_command(cmd)
    if tokens is None:
        return False
    allowed = _build_allowlist(allowlist)
    if not allowed:
        return False
    return tokens[0] in allowed
