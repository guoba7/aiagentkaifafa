"""RBAC：角色与权限判断。

角色设计（为什么三级而非更细）：
- admin：可管理（查看审计、改配额等）。
- operator：可执行写操作（下单/改数据/约时间）。
- viewer：只读，仅能发起对话，不能确认写操作。

写操作确认本身就是一道权限门（第 3 课 + 第 7 课）：viewer 无权确认写操作，
越权会被拦截并审计。角色越简单越不容易出权限漏洞，够用即可，不过度设计。
"""
from enum import StrEnum


class Role(StrEnum):
    ADMIN = "admin"
    OPERATOR = "operator"
    VIEWER = "viewer"


# 角色等级：数值越大权限越高。用于「能否执行写操作」这类比较。
_ROLE_LEVEL = {Role.VIEWER: 0, Role.OPERATOR: 1, Role.ADMIN: 2}


def can_write(role: str) -> bool:
    """执行写操作（确认下单/改数据等）需要 operator 及以上。"""
    return _ROLE_LEVEL.get(Role(role), 0) >= _ROLE_LEVEL[Role.OPERATOR]


def can_admin(role: str) -> bool:
    """管理操作（查看审计日志等）需要 admin。"""
    return role == Role.ADMIN.value
