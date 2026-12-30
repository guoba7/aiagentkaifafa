"""系统层沙箱命令 / profile 生成器（**仅生成文本，不执行、不加载**）。

安全边界（必须遵守）：

- 本模块只拼接 profile 文本与 argv 列表，**不会执行任何外部命令**，也没有
  导入 ``subprocess``、``os.system`` 等执行接口；
- **不主动加载** ``sandbox-exec``、``pfctl``、``seccomp`` 或任何系统级隔离机制，
  不修改内核、防火墙、命名空间、AppArmor 等系统配置；
- ``build_sandbox_exec_command`` 只返回命令数组，是否、何时、以何种受控方式
  运行必须由课程环境人工审查决定；
- ``build_pfctl_syntax_check_command`` 只生成 ``pfctl -nf <file>``：``-n`` 表示
  仅解析规则、不加载到内核；本模块绝不生成 ``pfctl -f`` 加载规则或 ``pfctl -e``
  启用 pf 的参数；
- ``build_seccomp_profile`` 只返回示意性的 JSON 文本，不加载到内核或容器运行时。

本模块用于课堂讲解“最小权限配置长什么样、命令如何封装”，不能当作真正的
系统沙箱来实现隔离；真实隔离需要操作系统与容器运行时支持。
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence as ABCSequence
from typing import Iterable, List, Optional, Tuple

__all__ = [
    "BOUNDARY_NOTICE",
    "build_profile",
    "build_sandbox_exec_command",
    "build_pfctl_syntax_check_command",
    "build_seccomp_profile",
]

BOUNDARY_NOTICE = (
    "仅生成 profile 文本与命令参数列表，不主动加载 sandbox-exec / pfctl / seccomp："
    "不执行外部命令、不修改系统防火墙或内核隔离配置；pfctl 只生成 -nf 语法校验命令，"
    "绝不生成加载规则或启用 pf 的参数。"
)

_SECCOMP_SYSCALL_RE = re.compile(r"^[a-z][a-z0-9_]*$")


def _escape_sbpl_path(path: object, label: str) -> str:
    if not isinstance(path, str) or not path:
        raise ValueError("{} 必须是非空路径字符串".format(label))
    if "\x00" in path or any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in path):
        raise ValueError("{} 不能包含控制字符".format(label))
    if not path.startswith("/"):
        raise ValueError("{} 必须是绝对路径（以 / 开头）".format(label))
    return path.replace("\\", "\\\\").replace('"', '\\"')


def _normalize_paths(paths: Iterable[str], label: str) -> Tuple[str, ...]:
    if isinstance(paths, str):
        items: Iterable[str] = (paths,)
    else:
        items = paths
    cleaned: List[str] = []
    for path in items:
        escaped = _escape_sbpl_path(path, label)
        if escaped not in cleaned:
            cleaned.append(escaped)
    return tuple(cleaned)


def build_profile(
    read_roots: Iterable[str] = (),
    write_roots: Iterable[str] = (),
) -> str:
    """生成默认拒绝的 SBPL 风格教学 profile 文本（不会加载或执行）。

    ``read_roots`` / ``write_roots`` 中的路径必须是绝对路径；网络访问始终默认
    拒绝。返回值只是可供课堂阅读的字符串。
    """
    read_paths = _normalize_paths(read_roots, "read_roots")
    write_paths = _normalize_paths(write_roots, "write_roots")

    lines = [
        "(version 1)",
        ";; skills-box 教学 profile 文本：仅生成，不由本模块加载",
        "(deny default)",
        ";; 网络访问默认拒绝，未授予任何网络权限",
    ]
    for path in read_paths:
        lines.append('(allow file-read* (subpath "{}"))'.format(path))
    for path in write_paths:
        lines.append('(allow file-write* (subpath "{}"))'.format(path))
    return "\n".join(lines) + "\n"


def build_sandbox_exec_command(
    argv: ABCSequence,
    profile_text: Optional[str] = None,
    profile_path: Optional[str] = None,
) -> List[str]:
    """构造 ``sandbox-exec`` 命令数组（只构造，不执行）。

    ``argv`` 必须是非空参数序列（不能是单个字符串）；``profile_text`` 与
    ``profile_path`` 必须且只能提供一个。返回 ``["sandbox-exec", "-p", ...,
    *argv]`` 或 ``["sandbox-exec", "-f", ..., *argv]``。
    """
    if isinstance(argv, str) or not isinstance(argv, ABCSequence):
        raise TypeError("argv 必须是参数序列（Sequence[str]），不能是单个字符串")
    args = list(argv)
    if not args or not all(isinstance(item, str) for item in args):
        raise ValueError("argv 必须是非空字符串序列")
    if not args[0] or any("\x00" in item for item in args):
        raise ValueError("argv[0] 不能为空，参数中不能包含 NUL")

    if (profile_text is None) == (profile_path is None):
        raise ValueError("profile_text 与 profile_path 必须且只能提供一个")

    if profile_text is not None:
        if not isinstance(profile_text, str) or not profile_text.strip():
            raise ValueError("profile_text 必须是非空字符串")
        if "\x00" in profile_text:
            raise ValueError("profile_text 不能包含 NUL")
        return ["sandbox-exec", "-p", profile_text] + args

    if not isinstance(profile_path, str) or not profile_path.strip():
        raise ValueError("profile_path 必须是非空字符串")
    if "\x00" in profile_path or any(ord(ch) < 0x20 for ch in profile_path):
        raise ValueError("profile_path 不能包含控制字符")
    return ["sandbox-exec", "-f", profile_path] + args


def build_pfctl_syntax_check_command(ruleset_path: str) -> List[str]:
    """构造 ``pfctl -nf <ruleset>`` 语法校验命令（只构造，不执行、不加载规则）。"""
    if not isinstance(ruleset_path, str) or not ruleset_path.strip():
        raise ValueError("ruleset_path 必须是非空字符串")
    if "\x00" in ruleset_path or any(ord(ch) < 0x20 for ch in ruleset_path):
        raise ValueError("ruleset_path 不能包含控制字符")
    # -n：只解析规则、不加载到内核；-f：从文件读取规则；组合仅做语法检查。
    return ["pfctl", "-nf", ruleset_path]


def build_seccomp_profile(
    allowed_syscalls: Iterable[str] = ("read", "write", "exit", "exit_group"),
) -> str:
    """生成示意性的 seccomp JSON profile 文本（默认拒绝、显式白名单；不加载）。"""
    if isinstance(allowed_syscalls, str):
        names: Iterable[str] = (allowed_syscalls,)
    else:
        names = allowed_syscalls

    cleaned: List[str] = []
    for name in names:
        if not isinstance(name, str) or not _SECCOMP_SYSCALL_RE.match(name):
            raise ValueError("非法系统调用名：{!r}".format(name))
        if name not in cleaned:
            cleaned.append(name)
    if not cleaned:
        raise ValueError("allowed_syscalls 至少要包含一个系统调用名")

    profile = {
        "defaultAction": "SCMP_ACT_ERRNO",
        "architectures": ["SCMP_ARCH_X86_64", "SCMP_ARCH_AARCH64"],
        "syscalls": [
            {
                "names": cleaned,
                "action": "SCMP_ACT_ALLOW",
            }
        ],
    }
    return json.dumps(profile, indent=2, ensure_ascii=False) + "\n"
