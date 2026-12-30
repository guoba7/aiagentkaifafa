"""身份与访问控制：租户 / 所有者隔离判定。

``can_access(subject, resource, owner)`` 采用默认拒绝，只有满足以下条件之一
才返回 ``True``：

1. **本人访问**：主体与所有者的 ``id`` 相同，且两者的 ``tenant`` 值一致，
   或至少一方未提供租户（便于 ``"alice"`` 这样的无租户简写）；双方都提供
   租户但租户不同则视为跨租户，拒绝；
2. **同租户访问**：主体与所有者都属于同一个**非空** ``tenant``。

数据格式约定：

- ``subject``：``{"id": "alice", "tenant": "tenant-a"}``，也接受纯字符串
  ``"alice"`` 作为无租户简写；
- ``owner``：同上，表示目标资源的所有者与所属租户；
- ``resource``：非空字符串标识，或非空映射（如记录本身）。若映射中带有
  ``owner_id`` 或 ``tenant`` 字段，必须与 ``owner`` 一致，否则按越权/数据
  不一致拒绝（fail closed）。

空值、非字符串 id、空租户（只有非空租户才能“同租户”）、跨租户访问、缺失
字段或非法结构一律拒绝。本模块不提供隐式管理员通配；管理员访问同样必须
命中所有者或同租户规则，或由调用方显式构造合规的主体视图。
"""

from __future__ import annotations

from typing import Mapping, Optional, Tuple

__all__ = ["can_access"]


def _nonempty_str(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _parse_identity(value: object) -> Optional[Tuple[str, Optional[str]]]:
    """解析主体/所有者为 ``(id, tenant)``；非法结构返回 None。"""
    if isinstance(value, str):
        return (value, None) if value.strip() else None
    if not isinstance(value, Mapping):
        return None

    identifier = value.get("id")
    if not _nonempty_str(identifier):
        return None

    tenant_raw = value.get("tenant")
    if tenant_raw is None:
        tenant: Optional[str] = None
    elif _nonempty_str(tenant_raw):
        tenant = tenant_raw
    else:
        # tenant 字段存在但为空串/非字符串/纯空白：身份非法，拒绝。
        return None
    return identifier, tenant


def _resource_is_consistent(
    resource: object,
    owner_id: str,
    owner_tenant: Optional[str],
) -> bool:
    if resource is None:
        return False
    if isinstance(resource, str):
        return bool(resource.strip())
    if isinstance(resource, Mapping):
        if not resource:
            return False
        if "owner_id" in resource and resource.get("owner_id") != owner_id:
            return False
        if "tenant" in resource and resource.get("tenant") != owner_tenant:
            return False
        return True
    return False


def can_access(subject: object, resource: object, owner: object) -> bool:
    """判定 ``subject`` 能否访问由 ``owner`` 拥有的 ``resource``（默认拒绝）。"""
    subject_identity = _parse_identity(subject)
    owner_identity = _parse_identity(owner)
    if subject_identity is None or owner_identity is None:
        return False

    subject_id, subject_tenant = subject_identity
    owner_id, owner_tenant = owner_identity

    if not _resource_is_consistent(resource, owner_id, owner_tenant):
        return False

    # 本人访问：id 相同，且租户一致或至少一方未提供租户。
    if subject_id == owner_id and (
        subject_tenant == owner_tenant
        or subject_tenant is None
        or owner_tenant is None
    ):
        return True

    # 同租户访问：必须是非空且完全相等的租户。
    if subject_tenant is not None and subject_tenant == owner_tenant:
        return True

    return False
