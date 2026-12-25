"""配额：每租户每日请求上限，超配拦截（第 7 课）。

原理：
- 配额防滥用：某个租户无限制刷接口会拖垮服务、刷爆模型额度。
- 实现按「租户 + 自然日」统计当天已用请求数，超过配额上限即拒绝。
- 这里用 Postgres 的 upsert（INSERT ... ON CONFLICT）原子递增计数，
  避免并发下「读-改-写」竞态导致计数不准。

说明：生产环境配额计数通常放 Redis（高性能原子计数），本教学项目复用 Postgres
讲清「配额」这一概念即可，不引入额外组件。
"""
from app.config import get_settings
from app.db import get_pool


async def consume(tenant_id: str, limit: int | None = None) -> bool:
    """为租户消耗一次配额，返回是否仍有余额（True=放行，False=超限拒绝）。

    Args:
        tenant_id: 租户标识。
        limit: 配额上限；None 时取配置 default_quota。
    """
    limit = limit if limit is not None else get_settings().default_quota
    pool = await get_pool()
    async with pool.acquire() as conn:
        # 按自然日（CURRENT_DATE）统计；upsert 保证首次插入为 1、后续原子 +1。
        row = await conn.fetchrow(
            """
            INSERT INTO quota_usage (tenant_id, day, count)
            VALUES ($1, CURRENT_DATE, 1)
            ON CONFLICT (tenant_id, day)
            DO UPDATE SET count = quota_usage.count + 1
            RETURNING count
            """,
            tenant_id,
        )
        used = row["count"]
        return used <= limit
