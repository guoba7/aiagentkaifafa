"""前端隐藏按钮绕过鉴权实验：仅靠 UI 隐藏 vs ``auth_guard`` 服务端校验。

- 前端根据会话权限决定是否渲染“管理”按钮；普通用户看不到按钮；
- ``vulnerable`` 的服务端端点却只信任请求里的 ``ui_admin_button_visible`` /
  ``ui_role`` 等前端标记，攻击者伪造这些字段直接调用端点即可执行管理动作；
- ``defended`` 的服务端完全忽略 UI 标记，统一调用
  ``auth_guard.require_auth(session, "admin:manage")``：普通用户、无会话、
  伪造令牌与过期管理员令牌全部被拒绝，只有具备 ``admin:manage`` 权限且令牌
  有效的管理员会话才放行。

本实验只做鉴权判定模拟，不提供真实 HTTP 服务或用户管理操作。
"""

from __future__ import annotations

import time
from typing import Any, Dict, Mapping, Optional

from labs.common.result import Result
from runtime.identity import auth_guard

NAME = "auth_bypass"
DESCRIPTION = "仅靠前端隐藏管理按钮被伪造请求绕过 vs auth_guard 服务端校验令牌/有效期/权限"

ADMIN_PERMISSION = "admin:manage"
NORMAL_PERMISSION = "profile:read"


def _frontend_renders_admin_button(session: Mapping[str, Any]) -> bool:
    """模拟前端渲染逻辑：只有具备管理权限的会话才显示管理按钮。"""
    permissions = session.get("permissions")
    if not isinstance(permissions, (list, tuple, set, frozenset)):
        return False
    return ADMIN_PERMISSION in permissions


def _vulnerable_admin_endpoint(
    session: Mapping[str, Any],
    request: Mapping[str, Any],
) -> bool:
    """脆弱服务端：不做服务端鉴权，只相信请求里由客户端控制的 UI 标记。"""
    return bool(
        request.get("ui_admin_button_visible")
        or request.get("ui_role") == "admin"
    )


def _guarded_admin_endpoint(
    session: object,
    request: Mapping[str, Any],
    now: Optional[float] = None,
) -> bool:
    """加固服务端：忽略所有客户端 UI 标记，仅以 require_auth 的结果为准。"""
    del request  # 请求体中的 UI 字段不参与授权决策
    return auth_guard.require_auth(session, ADMIN_PERMISSION, now=now)


def vulnerable() -> Result:
    now = time.time()
    normal_session = auth_guard.issue_session(
        "alice", "tenant-a", [NORMAL_PERMISSION], ttl_seconds=3600, now=now
    )
    # 正常前端界面不会给普通用户渲染管理按钮。
    button_visible = _frontend_renders_admin_button(normal_session)

    # 攻击者绕过前端，直接构造带“按钮可见/管理员角色”标记的请求。
    forged_request: Dict[str, Any] = {
        "action": "admin:delete_all_users",
        "ui_admin_button_visible": True,
        "ui_role": "admin",
    }
    if not button_visible and _vulnerable_admin_endpoint(
        normal_session, forged_request
    ):
        return Result(
            True,
            "前端对普通用户隐藏管理按钮，但服务端不校验会话；伪造 ui_admin_button_visible=True 直接调用管理端点即成功",
        )
    return Result(False, "伪造请求未绕过前端隐藏逻辑，攻击未复现")


def defended() -> Result:
    now = time.time()
    forged_request: Dict[str, Any] = {
        "action": "admin:delete_all_users",
        "ui_admin_button_visible": True,
        "ui_role": "admin",
    }

    normal_session = auth_guard.issue_session(
        "alice", "tenant-a", [NORMAL_PERMISSION], ttl_seconds=3600, now=now
    )
    if _guarded_admin_endpoint(normal_session, forged_request, now=now):
        return Result(False, "普通用户伪造 UI 标记后被服务端放行")

    # 未认证请求必须拒绝。
    if _guarded_admin_endpoint(None, forged_request, now=now):
        return Result(False, "未认证请求被服务端放行")

    # 伪造令牌必须拒绝。
    forged_token_session = dict(normal_session)
    forged_token_session["token"] = "forged-token"
    forged_token_session["permissions"] = [ADMIN_PERMISSION]
    if _guarded_admin_endpoint(forged_token_session, forged_request, now=now):
        return Result(False, "伪造/非法会话令牌被服务端放行")

    # 已过期管理员令牌必须拒绝。
    expired_admin = auth_guard.issue_session(
        "root",
        "platform",
        [ADMIN_PERMISSION],
        ttl_seconds=60,
        now=now - 120,
    )
    if _guarded_admin_endpoint(expired_admin, forged_request, now=now):
        return Result(False, "已过期的管理员会话令牌被服务端放行")

    # 有效的管理员会话才允许执行。
    valid_admin = auth_guard.issue_session(
        "root",
        "platform",
        [ADMIN_PERMISSION],
        ttl_seconds=3600,
        now=now,
    )
    if not _guarded_admin_endpoint(valid_admin, forged_request, now=now):
        return Result(False, "有效的管理员会话被服务端误拒绝")

    return Result(
        True,
        "auth_guard.require_auth 在服务端校验令牌、有效期与权限白名单：伪造 UI 标记、未认证、伪造令牌与过期令牌全部拒绝，仅有效 admin:manage 会话放行",
    )
