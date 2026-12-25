"""评测入口：一键跑三件套并输出数字（第 5 课）。

用法（在 backend 容器内）：
    python -m app.eval.run

输出示例：
    检索  hit@3=0.875  MRR=0.792
    生成  faithfulness=0.82  correctness=0.90
    工具  正确率=1.0

三件套分别回答：检索准不准（hit@k/MRR）、生成好不好（faithfulness/correctness）、
工具调用对不对（正确率）。生成评测需要先跑一遍检索+生成得到回答，再交给 judge 打分。
"""
import asyncio

from app.eval import retrieval, tools_eval
from app.eval.golden import GOLDEN
from app.eval import judge


async def _generate_answers() -> dict[str, str]:
    """为金标集里的读操作题跑一遍检索+生成，产出 {question: answer}。

    说明：这里不经过 HTTP，直接调用 graph 的检索+生成逻辑，简化评测闭环。
    """
    from app.core.domains import get_domain
    from app.core.llm import get_llm
    from app.retrieval.embedder import get_embedder
    from app.retrieval.vector_store import VectorStore
    from langchain_core.messages import HumanMessage, SystemMessage

    store = VectorStore(get_embedder())
    llm = get_llm()
    answers: dict[str, str] = {}

    for item in GOLDEN:
        if item["expected_tool"] is not None:
            continue
        doc_id = "sales" if item["question"] in ("你们的基础版套餐多少钱？", "有没有免费试用？") else "consulting"
        docs = await store.search(item["question"], top_k=4, doc_id=doc_id)
        context = "\n\n".join(f"[{i+1}] {d['content']}" for i, d in enumerate(docs))
        domain = get_domain(doc_id)
        resp = await llm.ainvoke([
            SystemMessage(content=domain["system_prompt"].format(context=context)),
            HumanMessage(content=item["question"]),
        ])
        answers[item["question"]] = resp.content
    return answers


async def main() -> None:
    print("=" * 50)
    print("评测三件套（第 5 课）")
    print("=" * 50)

    # 1. 检索评测（hit@k / MRR）
    r = await retrieval.evaluate(k=3)
    print(f"\n[检索]  hit@3 = {r['hit@k']}   MRR = {r['mrr']}   (n={r['n']})")

    # 2. 工具调用评测（正确率）
    t = await tools_eval.evaluate()
    print(f"[工具]  正确率 = {t['tool_accuracy']}   (n={t['n']})")
    for it in t["per_item"]:
        flag = "✓" if it["ok"] else "✗"
        print(f"        {flag} {it['question']}  → 期望 {it['expected']} / 实际 {it['got']}")

    # 3. 生成评测（LLM-as-judge）
    answers = await _generate_answers()
    g = await judge.evaluate(answers)
    print(f"[生成]  faithfulness = {g['faithfulness']}   correctness = {g['correctness']}   (n={g['n']})")

    print("\n完成。")


if __name__ == "__main__":
    asyncio.run(main())
