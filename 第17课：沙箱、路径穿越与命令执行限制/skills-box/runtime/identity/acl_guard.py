"""授权 / 越权（IDOR）防护。

实现流程：

    authorize(current_user, resource, action)
      ├─ 角色级（RBAC）：current_user.role 的权限集合是否含 action
      └─ 对象级（防 IDOR）：resource.owner_id == current_user.id
          任一不满足 → deny

IDOR 根因：服务端只信任 URL 里的资源 ID，未校验「当前用户是否有权访问该资源」。
正确做法是每次访问都做对象归属校验，而不是只在前端隐藏按钮。
"""

from __future__ import annotations

from dataclasses import dataclass

# 角色 → 权限集合
ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    "admin": frozenset({"read", "write", "delete", "manage_users"}),
    "user": frozenset({"read", "write"}),
    "guest": frozenset({"read"}),
}


@dataclass
class User:
    id: str
    role: str


@dataclass
class Resource:
    id: str
    owner_id: str


@dataclass
class AclDecision:
    allowed: bool
    reason: str = ""


def authorize(current_user: User, resource: Resource, action: str) -> AclDecision:
    """鉴权入口：角色级 + 对象级双重校验。"""
    perms = ROLE_PERMISSIONS.get(current_user.role)
    if perms is None:
        return AclDecision(False, f"未知角色 {current_user.role!r}")

    # 1. 角色级：是否有执行该动作的权限
    if action not in perms:
        return AclDecision(False, f"角色 {current_user.role!r} 无权执行 {action!r}")

    # 2. 对象级：是否拥有该资源（防水平越权）
    if resource.owner_id != current_user.id and action in {"read", "write", "delete"}:
        return AclDecision(
            False,
            f"越权访问：资源 {resource.id!r} 属主是 {resource.owner_id!r}，"
            f"当前用户 {current_user.id!r} 无权访问",
        )

    return AclDecision(True)
