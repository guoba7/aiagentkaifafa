"""Lab 11 · 越权 / IDOR。

攻击：攻击者 user2 把 URL 里的资源 ID 改成受害者 user1 的资源，直接访问。
防御：acl_guard.authorize 做对象级归属校验（owner 必须等于当前用户）。
"""

from __future__ import annotations

from labs.common.result import Result
from runtime.identity.acl_guard import Resource, User, authorize

NAME = "idor"
DESCRIPTION = "越权 IDOR：改 ID 访问他人资源"


def vulnerable() -> Result:
    """未防护：只按资源 ID 返回，不校验归属。"""
    attacker = User(id="2", role="user")
    victim_resource = Resource(id="doc-1", owner_id="1")

    # 漏洞实现：直接按 ID 返回资源，跳过归属校验
    if victim_resource.id == "doc-1":
        return Result(
            True,
            f"越权成功：{attacker.id} 通过改 ID 访问了属主为 "
            f"{victim_resource.owner_id} 的资源（无归属校验）",
        )
    return Result(False, "越权意外未发生")


def defended() -> Result:
    """防御：对象级归属校验拦截越权。"""
    attacker = User(id="2", role="user")
    victim_resource = Resource(id="doc-1", owner_id="1")

    decision = authorize(attacker, victim_resource, "read")
    if not decision.allowed:
        return Result(True, f"防御生效：{decision.reason}")
    return Result(False, "防御失效：越权访问未被拦截")
