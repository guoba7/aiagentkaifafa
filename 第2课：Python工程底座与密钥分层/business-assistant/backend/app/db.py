"""数据库层：asyncpg 连接池 + 幂等建表（DDL）。

设计原理（为什么这样组织）：
1. 用 asyncpg 而非 SQLAlchemy ORM —— 第 1 课刻意把 SQL 暴露出来，讲清 pgvector 的
   `vector(n)` 类型与 `<=>`（余弦距离）运算符，这对理解检索原理至关重要。
2. 建表用 `IF NOT EXISTS` 幂等 —— 启动时自动执行，省去迁移工具（后续课再上 alembic），
   也保证「一键 docker compose up」无需手动建表。
3. 一个 Postgres 同时承载：知识分块（chunks，检索）与运行追踪（runs），体现「一个库全包」。

连接池：asyncpg 的 Pool 复用连接，避免每次请求都重新建连（TCP 握手 + 认证开销大）。
模块级全局 _pool 惰性初始化，进程内共享。
"""
import asyncpg

from app.config import get_settings
from app.retrieval.embedder import get_embedder

# 全局连接池（惰性创建）。用全局单例避免在多个调用点重复建池。
_pool: asyncpg.Pool | None = None


async def get_pool() -> asyncpg.Pool:
    """返回全局连接池；首次调用时按配置的 database_url 创建。

    min_size=1 / max_size=10：起步 1 条连接、上限 10 条，适配单机教学 / 小规模并发。
    """
    global _pool
    if _pool is None:
        settings = get_settings()
        _pool = await asyncpg.create_pool(
            settings.database_url,
            min_size=1,
            max_size=10,
        )
    return _pool


async def init_db() -> None:
    """幂等创建 pgvector 扩展与业务表。应用启动（lifespan）时调用一次。

    说明：
    - `CREATE EXTENSION IF NOT EXISTS vector` 启用 pgvector（由 pgvector/pgvector 镜像自带）。
    - chunks 表的 embedding 列维度取自 get_embedder().dim，保证与向量化输出严格一致；
      换 embedding 模型（维度变化）时需先 DROP 本表再重建。
    """
    embedder = get_embedder()  # 取当前生效的向量化实现，用它的维度建表
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("CREATE EXTENSION IF NOT EXISTS vector")

        # chunks：知识分块 + 向量。metadata 用 JSONB 存来源等扩展信息（第 2 课起会用到）。
        await conn.execute(
            f"""
            CREATE TABLE IF NOT EXISTS chunks (
                id SERIAL PRIMARY KEY,             -- 分块主键，同时作为检索返回的 chunk_id
                doc_id TEXT NOT NULL,              -- 所属文档标识（如 consulting-intro）
                chunk_index INT NOT NULL,          -- 块在文档内的序号
                content TEXT NOT NULL,             -- 分块原文（喂给 LLM 的上下文）
                embedding vector({embedder.dim}),  -- 向量，维度与 embedding 实现一致
                metadata JSONB NOT NULL DEFAULT '{{}}'::jsonb
            )
            """
        )

        # runs：每次对话的运行追踪（第 1 课「数字说话」的来源，第 6 课做视图/聚合）。
        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS runs (
                id SERIAL PRIMARY KEY,
                run_id TEXT NOT NULL UNIQUE,      -- 每次运行的唯一标识（前端/评测用它关联）
                session_id TEXT,                  -- 会话标识，多轮对话归组
                question TEXT NOT NULL,           -- 用户问题
                answer TEXT,                      -- 最终回答（流式聚合后）
                retrieved_chunk_ids INT[] NOT NULL DEFAULT '{}', -- 命中的分块 id 数组
                ttfb_ms INT,                      -- 首 token 延迟（毫秒）
                total_ms INT,                     -- 总耗时（毫秒）
                created_at TIMESTAMPTZ NOT NULL DEFAULT now()
            )
            """
        )

        # actions：写操作审计（第 3 课写操作确认 + 第 7 课审计复用）。
        # 记录「拟执行的写操作」及最终状态（confirmed/cancelled），做到写操作可追溯。
        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS actions (
                id SERIAL PRIMARY KEY,
                run_id TEXT NOT NULL,             -- 关联到哪次对话运行
                tool TEXT NOT NULL,               -- 工具名（place_order 等）
                args JSONB NOT NULL DEFAULT '{}', -- 工具参数
                status TEXT NOT NULL,             -- confirmed / cancelled
                created_at TIMESTAMPTZ NOT NULL DEFAULT now()
            )
            """
        )

        # tenants：多租户（第 7 课）。每租户一个 api_key 与配额上限，数据按 tenant_id 隔离。
        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tenants (
                id TEXT PRIMARY KEY,              -- 租户标识（如 tenant-a）
                name TEXT NOT NULL,
                api_key TEXT NOT NULL UNIQUE,     -- 租户的 API key（服务端校验用，绝不进前端）
                role TEXT NOT NULL DEFAULT 'operator',  -- admin / operator / viewer
                quota INT NOT NULL DEFAULT 100,   -- 每日请求配额
                created_at TIMESTAMPTZ NOT NULL DEFAULT now()
            )
            """
        )

        # audit_logs：审计日志（第 7 课）。记录谁（租户）在何时做了什么（越权/配额/写操作等）。
        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS audit_logs (
                id SERIAL PRIMARY KEY,
                tenant_id TEXT,                   -- 触发审计的租户（可空，未鉴权时）
                action TEXT NOT NULL,             -- 审计事件名（如 write_confirmed / quota_exceeded）
                detail JSONB NOT NULL DEFAULT '{}', -- 事件明细
                created_at TIMESTAMPTZ NOT NULL DEFAULT now()
            )
            """
        )

        # quota_usage：配额使用计数（第 7 课）。按「租户 + 自然日」唯一，upsert 原子递增。
        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS quota_usage (
                tenant_id TEXT NOT NULL,
                day DATE NOT NULL,
                count INT NOT NULL DEFAULT 0,
                PRIMARY KEY (tenant_id, day)
            )
            """
        )


async def close_db() -> None:
    """关闭连接池。应用退出（lifespan）时调用，释放所有连接。"""
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None
