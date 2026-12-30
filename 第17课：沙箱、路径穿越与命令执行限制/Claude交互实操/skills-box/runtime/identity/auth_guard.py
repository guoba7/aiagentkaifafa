"""身份认证与会话鉴权守卫（服务端校验）。

设计目标：演示“前端隐藏按钮不是鉴权；权限必须在服务端校验”。核心原语：

- ``issue_session(...)``：生成带随机会话令牌、主体、租户、权限白名单与
  签发/过期时间戳的会话（教学用内存模型，不是生产级令牌服务）；
- ``is_valid_token(token)`` / ``validate_token(token, session=None)``：简单会话
  令牌格式校验（``sess_`` 前缀 + 足够长度）、吊销检查，以及与会话时间窗口的
  联合校验；
- ``revoke_token(token)``：把令牌加入内存吊销集合；
- ``require_auth(session, permission, now=None)``：**默认拒绝**的完整校验——
  会话结构合法、令牌有效且未吊销、令牌未过期（``session_guard``）、主体
  非空、且权限被会话的 ``permissions`` 白名单显式包含。任何一步失败都返回
  ``False``，不读取客户端传来的“按钮可见”“角色=admin”等 UI 标记。

``session`` 结构示例::

    {
        "token": "sess_...",          # 必填，令牌格式合法且未吊销
        "subject": "alice",           # 必填，非空字符串
        "tenant": "tenant-a",         # 可选，供 acl_guard 使用
        "permissions": ["profile:read"],  # 显式权限白名单
        "issued_at": 1700000000.0,    # 必填，Unix 秒
        "expires_at": 1700003600.0,   # 必填，Unix 秒
    }

注意：这是课堂模拟，不含持久化会话存储、签名令牌或防重放机制；生产系统应使用
服务端会话存储或签名令牌（如带过期与受众校验的 JWT/PASETO），并配合 HTTPS。
"""

from __future__ import annotations

import re
import secrets
from typing import Any, Dict, FrozenSet, Iterable, Mapping, Optional, Set, Union

from runtime.identity import session_guard

__all__ = [
    "TOKEN_PREFIX",
    "issue_session",
    "is_valid_token",
    "validate_token",
    "revoke_token",
    "is_token_revoked",
    "require_auth",
]

TOKEN_PREFIX = "sess_"
TOKEN_BODY_BYTES = 24
_TOKEN_RE = re.compile(r"^sess_[A-Za-z0-9_-]{16,}$")

# 进程内吊销列表，仅用于教学演示与单元测试（重启即清空）。
_REVOKED_TOKENS: Set[str] = set()


def is_token_revoked(token: object) -> bool:
    """令牌是否已在当前进程被吊销。"""
    return isinstance(token, str) and token in _REVOKED_TOKENS


def is_valid_token(token: object) -> bool:
    """简单会话令牌校验：格式合法且未被吊销。"""
    if not isinstance(token, str):
        return False
    if token in _REVOKED_TOKENS:
        return False
    return bool(_TOKEN_RE.fullmatch(token))


def validate_token(
    token: object,
    session: Optional[Mapping[str, Any]] = None,
    now: Optional[float] = None,
) -> bool:
    """校验令牌；若同时传入 ``session``，还要求令牌匹配且会话时间窗口有效。"""
    if not is_valid_token(token):
        return False
    if session is None:
        return True
    if not isinstance(session, Mapping):
        return False
    if session.get("token") != token:
        return False
    return session_guard.is_session_valid(session, now=now)


def revoke_token(token: str) -> None:
    """吊销令牌（加入进程内吊销集合）；后续校验立即失败。"""
    if isinstance(token, str) and token:
        _REVOKED_TOKENS.add(token)


def _normalize_permissions(value: object) -> Optional[Set[str]]:
    """把权限白名单规范为集合；字符串按单个权限处理，非法结构返回 None。"""
    if isinstance(value, str):
        return {value} if value else set()
    if isinstance(value, (list, tuple, set, frozenset)):
        items = list(value)
    else:
        return None
    if not all(isinstance(item, str) and item for item in items):
        return None
    return set(items)


def issue_session(
    subject: str,
    tenant: Optional[str],
    permissions: Iterable[str],
    ttl_seconds: float = session_guard.DEFAULT_TTL_SECONDS,
    now: Optional[float] = None,
) -> Dict[str, Any]:
    """签发教学用会话：随机令牌 + 主体/租户 + 权限白名单 + 有效时间窗口。"""
    if not isinstance(subject, str) or not subject.strip():
        raise ValueError("subject 必须是非空字符串")
    if tenant is not None and (not isinstance(tenant, str) or not tenant.strip()):
        raise ValueError("tenant 必须是非空字符串或 None")

    if isinstance(permissions, str):
        raw_permissions = [permissions] if permissions else []
    else:
        try:
            raw_permissions = list(permissions)
        except TypeError as exc:
            raise TypeError("permissions 必须是字符串的可迭代对象") from exc
    if not all(isinstance(item, str) and item for item in raw_permissions):
        raise ValueError("permissions 中的每一项都必须是非空字符串")

    issued_at, expires_at = session_guard.create_session_window(
        ttl_seconds=ttl_seconds, now=now
    )
    token = TOKEN_PREFIX + secrets.token_urlsafe(TOKEN_BODY_BYTES)
    return {
        "token": token,
        "subject": subject,
        "tenant": tenant,
        "permissions": sorted(set(raw_permissions)),
        "issued_at": issued_at,
        "expires_at": expires_at,
    }


def require_auth(
    session: object,
    permission: object,
    now: Optional[float] = None,
) -> bool:
    """服务端鉴权：未认证、令牌无效/被吊销/已过期或权限不在白名单时拒绝。"""
    if not isinstance(session, Mapping):
        return False

    # 显式未认证或已撤销标记优先拒绝。
    if session.get("authenticated") is False or session.get("revoked") is True:
        return False

    token = session.get("token")
    if not is_valid_token(token):
        return False

    # 统一使用调用方给定的 now（默认当前时间）校验会话时间窗口，便于确定性测试。
    if not session_guard.is_session_valid(session, now=now):
        return False

    subject = session.get("subject")
    if not isinstance(subject, str) or not subject.strip():
        return False

    if not isinstance(permission, str) or not permission:
        return False

    permissions = _normalize_permissions(session.get("permissions"))
    if permissions is None:
        return False
    return permission in permissions
