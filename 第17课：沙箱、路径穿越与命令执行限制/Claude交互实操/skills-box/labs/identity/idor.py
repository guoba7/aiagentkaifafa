"""IDOR（不安全的直接对象引用）实验：按 id 任意读取 vs 所有者/租户隔离。

全部记录均为合成假数据：

- ``101`` 属于 ``alice``（``tenant-a``）；
- ``102`` 属于 ``bob``（``tenant-a``）；
- ``103`` 属于 ``carol``（``tenant-b``）。

当前登录主体为 ``alice``（``tenant-a``）。``vulnerable`` 的实现只按记录 id
查找并返回对象，不做归属校验，因此 alice 修改 id 就能读取 carol 的跨租户
记录；``defended`` 调用 ``acl_guard.can_access(subject, resource, owner)``，
只允许本人记录与同租户记录，跨租户访问返回 ``None``。
"""

from __future__ import annotations

from typing import Any, Dict, Mapping, Optional

from labs.common.result import Result
from runtime.identity import acl_guard

NAME = "idor"
DESCRIPTION = "按 id 直接读取任意用户记录（跨租户越权）vs acl_guard 所有者/同租户校验"

ALICE: Dict[str, str] = {"id": "alice", "tenant": "tenant-a"}

# 合成用户记录：owner_id / tenant 用于归属判定，note 为虚构文本。
RECORDS: Dict[str, Dict[str, Any]] = {
    "101": {
        "id": "101",
        "owner_id": "alice",
        "tenant": "tenant-a",
        "note": "alice 的合成私有笔记",
    },
    "102": {
        "id": "102",
        "owner_id": "bob",
        "tenant": "tenant-a",
        "note": "bob 的合成私有笔记",
    },
    "103": {
        "id": "103",
        "owner_id": "carol",
        "tenant": "tenant-b",
        "note": "carol 的合成私有笔记",
    },
}

CROSS_TENANT_ID = "103"
OWN_ID = "101"
SAME_TENANT_ID = "102"


def _naive_fetch(record_id: str) -> Optional[Dict[str, Any]]:
    """脆弱实现：直接按 id 查表返回，不检查当前主体是否拥有访问权限。"""
    return RECORDS.get(record_id)


def _guarded_fetch(
    subject: Optional[Mapping[str, Any]],
    record_id: str,
) -> Optional[Dict[str, Any]]:
    """加固实现：先取记录与 owner，再交由 acl_guard 做租户/所有者隔离判定。"""
    record = RECORDS.get(record_id)
    if record is None:
        return None

    owner = {"id": record["owner_id"], "tenant": record["tenant"]}
    if not acl_guard.can_access(subject, record, owner):
        return None
    return record


def vulnerable() -> Result:
    # 攻击者 alice 把请求中的 id 从自己的 101 改成 carol 的 103。
    record = _naive_fetch(CROSS_TENANT_ID)
    if (
        record is not None
        and record["owner_id"] == "carol"
        and record["tenant"] == "tenant-b"
    ):
        return Result(
            True,
            "未校验记录归属：tenant-a 的 alice 把 id 改为 103 即直接读取到 tenant-b 中 carol 的记录（合成假数据）",
        )
    return Result(False, "按 id 未读取到跨租户记录，攻击未复现")


def defended() -> Result:
    cross = _guarded_fetch(ALICE, CROSS_TENANT_ID)
    if cross is not None:
        return Result(False, "acl_guard 未拦截跨租户访问：alice 仍读到 id=103")

    if _guarded_fetch(None, OWN_ID) is not None:
        return Result(False, "acl_guard 未拒绝无主体（未认证）访问")

    own = _guarded_fetch(ALICE, OWN_ID)
    if own is None or own["owner_id"] != "alice":
        return Result(False, "acl_guard 误拦截了 alice 读取本人记录 id=101")

    same_tenant = _guarded_fetch(ALICE, SAME_TENANT_ID)
    if same_tenant is None or same_tenant["owner_id"] != "bob":
        return Result(False, "acl_guard 误拦截了同租户记录 id=102")

    if _guarded_fetch(ALICE, "999") is not None:
        return Result(False, "不存在的记录 id=999 处理异常")

    return Result(
        True,
        "acl_guard 默认拒绝：tenant-a 的 alice 访问 tenant-b/carol 的 id=103 被拦截；本人记录 101 与同租户记录 102 正常放行",
    )
