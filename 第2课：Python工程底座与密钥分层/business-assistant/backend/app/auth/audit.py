"""审计日志：把关键事件落库，做到「谁在何时做了什么」可追溯（第 7 课）。

设计点：
- 一条日志 = tenant_id + action + detail(JSONB)，结构统一，便于按租户/事件检索。
- 审计是「事后追责」的基础：越权尝试、写操作确认、配额超限都记一条，
  即使操作被拒绝也留痕（拒绝本身也是重要审计信息）。
"""
import json

from app.db import get_pool


async def log(action: str, tenant_id: str | None, detail: dict | None = None) -> None:
    """写入一条审计日志。detail 为事件明细，序列化为 JSONB 存储。"""
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO audit_logs (tenant_id, action, detail)
            VALUES ($1, $2, $3::jsonb)
            """,
            tenant_id,
            action,
            json.dumps(detail or {}, ensure_ascii=False),
        )
