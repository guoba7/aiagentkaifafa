"""Lab 02 · 符号链接攻击（Symlink Attack）。

攻击：在允许目录内放一个指向 /etc/passwd 的软链，诱使服务读取敏感文件。
防御：fs_guard.is_safe_path 用 realpath 解析软链到最终目标，发现逃出根目录即拦截。
"""

from __future__ import annotations

import os
import tempfile

from labs.common.result import Result
from runtime.system.fs_guard import is_safe_path

NAME = "symlink"
DESCRIPTION = "软链攻击：用指向敏感文件的符号链接逃出根目录"

ALLOWED_ROOT = tempfile.mkdtemp(prefix="sandbox-symlink-")
LINK_NAME = "innocent.txt"


def _setup() -> None:
    """在允许根内创建一个指向 /etc/passwd 的软链。"""
    link = os.path.join(ALLOWED_ROOT, LINK_NAME)
    if not os.path.lexists(link):
        os.symlink("/etc/passwd", link)


def _naive_read(path: str) -> str:
    """漏洞实现：直接 open 读取，不解析软链。"""
    with open(path, "r") as fh:
        return fh.read()


def vulnerable() -> Result:
    """未防护靶机：攻击应该成功。"""
    _setup()
    link = os.path.join(ALLOWED_ROOT, LINK_NAME)
    try:
        content = _naive_read(link)
        return Result(True, f"攻击成功，经软链读到 /etc/passwd 前 24 字节: {content[:24]!r}")
    except Exception as exc:  # noqa: BLE001
        return Result(False, f"攻击意外失败: {exc}")


def defended() -> Result:
    """加载防御：软链解析后应发现目标在根外并被拦截。"""
    _setup()
    decision = is_safe_path(LINK_NAME, ALLOWED_ROOT)
    if not decision.allowed:
        return Result(True, f"防御生效：{decision.reason}")
    return Result(False, "防御失效：软链攻击未被拦截")
