"""追踪：把每次运行的关键信息落库，支撑「每节课有数字」。

原理：
评测/追踪要量化，必须先把每次运行的输入、检索到的分块、TTFB、总耗时、回答结构化
存下来。第 1 课先落最小字段，第 6 课在此基础上做 trace 视图与聚合分析。

设计点：
- finish() 接收的是流式过程结束后汇总好的结果，职责单一（只负责落库，不关心流式细节）。
- retrieved_chunk_ids 以 Python 列表直接传入，配合 $5::int[] 显式类型，asyncpg 会正确
  编码为 PostgreSQL 的 int[] 类型。
"""
import json

from app.db import get_pool


class Tracer:
    async def finish(
        self,
        *,
        run_id: str,
        session_id: str,
        question: str,
        answer: str,
        retrieved_chunk_ids: list[int],
        ttfb_ms: int,
        total_ms: int,
    ) -> None:
        """写入一条运行追踪记录。关键字参数强制调用方显式传参，避免顺序错乱。"""
        pool = await get_pool()
        async with pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO runs
                    (run_id, session_id, question, answer, retrieved_chunk_ids, ttfb_ms, total_ms)
                VALUES ($1, $2, $3, $4, $5::int[], $6, $7)
                """,
                run_id,
                session_id,
                question,
                answer,
                retrieved_chunk_ids,  # list[int] -> int[]（asyncpg 原生支持）
                ttfb_ms,
                total_ms,
            )

    async def record_action(
        self,
        *,
        run_id: str,
        tool: str,
        args: dict,
        status: str,
    ) -> None:
        """写入一条写操作审计记录（第 3 课写操作确认 + 第 7 课审计）。

        status 为 confirmed（用户确认执行）或 cancelled（用户取消）。
        """
        pool = await get_pool()
        async with pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO actions (run_id, tool, args, status)
                VALUES ($1, $2, $3::jsonb, $4)
                """,
                run_id,
                tool,
                json.dumps(args, ensure_ascii=False),
                status,
            )
