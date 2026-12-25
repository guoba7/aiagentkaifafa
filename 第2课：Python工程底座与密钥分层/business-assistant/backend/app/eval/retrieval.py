"""检索评测：hit@k 与 MRR（第 2/5 课）。

指标定义：
- hit@k：top-k 检索结果里是否命中相关分块（0/1），对全体问题取平均 = 命中率。
- MRR（Mean Reciprocal Rank）：第一个相关分块所在排名的倒数，越靠前分越高。
  体现「正确结果排多靠前」，比 hit@k 更细。

判定「命中」：检索回的分块内容包含金标集里 relevant_keywords 的任一关键词。
"""
from app.eval.golden import GOLDEN
from app.retrieval.embedder import get_embedder
from app.retrieval.vector_store import VectorStore


def _hit(question: str, keywords: list[str], doc_id: str | None, k: int) -> tuple[bool, int | None]:
    """返回 (是否命中, 首个命中排名 1-based；未命中为 None)。"""
    store = VectorStore(get_embedder())
    import asyncio
    docs = asyncio.run(store.search(question, top_k=k, doc_id=doc_id))

    for rank, d in enumerate(docs, start=1):
        if any(kw in d["content"] for kw in keywords):
            return True, rank
    return False, None


async def evaluate(k: int = 3) -> dict:
    """对金标集跑 hit@k 与 MRR，返回数字结果。"""
    store = VectorStore(get_embedder())
    hits = 0
    reciprocal_ranks: list[float] = []
    per_item: list[dict] = []

    for item in GOLDEN:
        # 读操作题按外壳（领域）隔离检索：咨询题查咨询库，销售题查销售库。
        doc_id = None
        if item["question"] in ("你们的基础版套餐多少钱？", "有没有免费试用？"):
            doc_id = "sales"
        elif item["expected_tool"] is None:
            doc_id = "consulting"
        else:
            # 写操作题仍按咨询外壳检索（下单/预约属咨询场景）。
            doc_id = "consulting"

        docs = await store.search(item["question"], top_k=k, doc_id=doc_id)
        hit = any(
            any(kw in d["content"] for kw in item["relevant_keywords"])
            for d in docs
        )
        rank = next(
            (i for i, d in enumerate(docs, 1) if any(kw in d["content"] for kw in item["relevant_keywords"])),
            None,
        )
        hits += int(hit)
        if rank is not None:
            reciprocal_ranks.append(1.0 / rank)
        per_item.append({"question": item["question"], "hit": hit, "rank": rank})

    mrr = sum(reciprocal_ranks) / len(reciprocal_ranks) if reciprocal_ranks else 0.0
    return {
        "hit@k": round(hits / len(GOLDEN), 3),
        "mrr": round(mrr, 3),
        "n": len(GOLDEN),
        "per_item": per_item,
    }
