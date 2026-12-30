"""Lab 01 · 路径穿越（Path Traversal）。

攻击：用 `../` 越权读取允许根目录之外的文件（宿主 /etc/passwd）。
防御：fs_guard.is_safe_path 做「规范化 + 软链解析 + 根目录约束」。
"""

from __future__ import annotations

import os
import tempfile

from labs.common.result import Result
from runtime.system.fs_guard import is_safe_path

NAME = "path-traversal"
DESCRIPTION = "路径穿越：用 ../ 越权读取根目录外的文件"

# 允许访问的根目录（模拟 Web 应用只应能访问自己的静态目录）
ALLOWED_ROOT = tempfile.mkdtemp(prefix="sandbox-lab-")

# 攻击 payload：足够多的 ../ 以爬出临时目录到达根，再指向 /etc/passwd
ATTACK = "../" * 10 + "etc/passwd"


def _setup() -> None:
    """在允许根内放一个正常文件，模拟被保护的数据。"""
    with open(os.path.join(ALLOWED_ROOT, "public.txt"), "w") as fh:
        fh.write("public data")


def _naive_read(user_path: str) -> str:
    """漏洞实现：把用户输入直接拼接到根目录后读取，不做任何校验。"""
    with open(os.path.join(ALLOWED_ROOT, user_path), "r") as fh:
        return fh.read()


def vulnerable() -> Result:
    """未防护靶机：攻击应该成功。"""
    _setup()
    try:
        content = _naive_read(ATTACK)
        return Result(True, f"攻击成功，越权读到 /etc/passwd 前 24 字节: {content[:24]!r}")
    except Exception as exc:  # noqa: BLE001
        return Result(False, f"攻击意外失败: {exc}")


def defended() -> Result:
    """加载防御：同一攻击应该被拦截。"""
    _setup()
    decision = is_safe_path(ATTACK, ALLOWED_ROOT)
    if not decision.allowed:
        return Result(True, f"防御生效：{decision.reason}")
    return Result(False, "防御失效：路径穿越未被拦截")
