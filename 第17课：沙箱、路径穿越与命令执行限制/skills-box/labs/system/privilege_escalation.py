"""Lab 03 · 提权 / 最小权限（Privilege Escalation）。

攻击：以 root 全权主体运行，可写系统文件（横向移动 / 提权面）。
防御：least_privilege 收敛权限，缺少 WRITE_FS 能力即被拒绝。
"""

from __future__ import annotations

from labs.common.result import Result
from runtime.system.caps_guard import (
    WRITE_FS,
    least_privilege,
    root_principal,
)

NAME = "privilege-escalation"
DESCRIPTION = "提权/最小权限：root 全权 vs 能力收敛"


def vulnerable() -> Result:
    """未防护：root 全权主体持有写文件能力。"""
    principal = root_principal()
    if principal.can(WRITE_FS):
        return Result(True, "root 全权主体可写系统文件（具备提权面）")
    return Result(False, "root 主体意外缺少写文件能力")


def defended() -> Result:
    """防御：按最小权限只授予读能力，写被拒绝。"""
    principal = least_privilege(["read_fs"])
    if not principal.can(WRITE_FS):
        return Result(True, "最小权限主体缺少写文件能力，越权写入被拒绝")
    return Result(False, "防御失效：写权限未被收敛")
