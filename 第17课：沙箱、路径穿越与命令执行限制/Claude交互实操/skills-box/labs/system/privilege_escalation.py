"""权限提升实验：朴素放行 vs ``caps_guard`` 最小权限默认拒绝。

本实验只做授权判定模拟，不会调用真实 ``sudo``、``chown`` 或任何系统命令。

- 脆弱实现只检查“有主体、有动作”就放行，于是沙箱主体可以请求 ``sudo`` / ``chown``；
- 加固实现通过 ``least_privilege(subject, action)`` 查白名单：``sandbox`` 只被
  显式授予 ``read_fs``，``sudo`` / ``chown`` 以及未知主体全部默认拒绝。
"""

from __future__ import annotations

from typing import Iterable, List

from labs.common.result import Result
from runtime.system import caps_guard

NAME = "privilege_escalation"
DESCRIPTION = "未授权主体请求 sudo/chown 提权：朴素放行 vs caps_guard 默认拒绝"

SUBJECT = "sandbox"
ESCALATION_ACTIONS = ("sudo", "chown")
UNKNOWN_SUBJECT = "anonymous"


def _naive_authorize(subject: str, action: str) -> bool:
    """脆弱实现：没有能力白名单，只要参数非空就视为已授权。"""
    return bool(subject and action)


def vulnerable() -> Result:
    granted: List[str] = [
        action
        for action in ESCALATION_ACTIONS
        if _naive_authorize(SUBJECT, action)
    ]
    if granted:
        return Result(
            True,
            "朴素授权未校验能力，允许 {} 请求 {}（仅授权模拟，未执行真实提权命令）".format(
                SUBJECT, "、".join(granted)
            ),
        )
    return Result(False, "朴素授权未放行提权动作，攻击未复现")


def defended() -> Result:
    if not caps_guard.least_privilege(SUBJECT, "read_fs"):
        return Result(
            False, "默认策略未授权 {} 的 read_fs，最小权限配置异常".format(SUBJECT)
        )

    escalated = [
        action
        for action in ESCALATION_ACTIONS
        if caps_guard.least_privilege(SUBJECT, action)
    ]
    if escalated:
        return Result(
            False,
            "caps_guard 错误放行了提权能力：{}".format("、".join(escalated)),
        )

    if caps_guard.least_privilege(UNKNOWN_SUBJECT, "read_fs"):
        return Result(False, "caps_guard 未对未知主体默认拒绝")

    return Result(
        True,
        "caps_guard 默认拒绝 {} 的 sudo/chown，仅显式放行白名单能力 read_fs；未知主体默认拒绝".format(
            SUBJECT
        ),
    )
