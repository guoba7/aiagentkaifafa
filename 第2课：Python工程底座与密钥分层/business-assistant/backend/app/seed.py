"""种子数据：首次启动时，若知识库/租户为空则自动灌入（幂等）。

设计原理：
- 自动灌种（幂等）让「一键 docker compose up」无需手动执行任何脚本，开箱即用。
- 外壳可切换：按 domains/*.yaml 声明的 seed_file 逐个灌入不同领域的知识库，
  换领域 = 加一个 yaml + 一份 seed_data，本文件零改动。
- 第 7 课多租户：灌入两个演示租户（admin 与 viewer 角色），供鉴权/配额/审计演示。

入口：main.py 的 lifespan 在 init_db() 之后调用 seed_if_empty()。
"""
from pathlib import Path

from app.core.domains import list_domains, get_domain
from app.db import get_pool
from app.retrieval.chunker import chunk_text
from app.retrieval.embedder import get_embedder
from app.retrieval.vector_store import VectorStore

# 演示租户（第 7 课）。api_key 仅存服务端，这里写死便于课程演示/测试；
# 生产环境应改为环境变量注入或随机生成。
DEMO_TENANTS = [
    {"id": "tenant-admin", "name": "管理员租户", "api_key": "demo-admin-key", "role": "admin", "quota": 1000},
    {"id": "tenant-viewer", "name": "只读租户", "api_key": "demo-viewer-key", "role": "viewer", "quota": 5},
]


async def seed_if_empty() -> None:
    """若 chunks 表为空则灌知识库；若 tenants 表为空则灌演示租户。均幂等。"""
    await _seed_documents()
    await _seed_tenants()


async def _seed_documents() -> None:
    """按 domains/*.yaml 逐个灌入知识库（每个领域一个 doc_id，支持外壳切换）。"""
    pool = await get_pool()
    async with pool.acquire() as conn:
        count = await conn.fetchval("SELECT COUNT(*) FROM chunks")
    if count and count > 0:
        return  # 已有数据则不重复灌入（幂等）

    store = VectorStore(get_embedder())
    data_dir = Path(__file__).parent / "seed_data"
    for domain_meta in list_domains():
        cfg = get_domain(domain_meta["name"])
        seed_file = cfg.get("seed_file")
        if not seed_file:
            continue
        text = (data_dir / seed_file).read_text(encoding="utf-8")
        chunks = [c.content for c in chunk_text(text)]
        # doc_id 用领域名，检索时可按领域隔离（外壳切换的存储侧体现）。
        n = await store.add_document(domain_meta["name"], chunks)
        print(f"[seed] domain={domain_meta['name']} doc={seed_file} chunks={n}")


async def _seed_tenants() -> None:
    """灌入演示租户（第 7 课多租户演示用）。"""
    pool = await get_pool()
    async with pool.acquire() as conn:
        count = await conn.fetchval("SELECT COUNT(*) FROM tenants")
    if count and count > 0:
        return
    async with pool.acquire() as conn:
        for t in DEMO_TENANTS:
            await conn.execute(
                """
                INSERT INTO tenants (id, name, api_key, role, quota)
                VALUES ($1, $2, $3, $4, $5)
                """,
                t["id"], t["name"], t["api_key"], t["role"], t["quota"],
            )
    print(f"[seed] tenants={len(DEMO_TENANTS)} (admin/viewer 演示租户)")
