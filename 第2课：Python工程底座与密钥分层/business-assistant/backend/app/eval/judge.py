"""生成评测：LLM-as-judge 打分 faithfulness 与 answer correctness（第 5 课）。

原理：生成式回答没有唯一标准答案，人工评又慢又贵，故用「一个大模型给另一个的输出
打分」。两个指标区分不同失败模式：
- faithfulness（忠实度）：答案是否忠于检索上下文、有没有编造（抓幻觉）。
- answer correctness（正确性）：答案与参考答案是否一致（抓准确性）。

实现：judge 用结构化 prompt 要求 LLM 输出 0~1 的分数；用 with_structured_output
拿到可解析的 {faithfulness, correctness}。无密钥时（LLM_MOCK）退化为按参考答案
关键词简单匹配，保证评测脚本零 key 也能跑出数字（虽不精确，但链路完整）。
"""
import json
import re
from dataclasses import dataclass

from app.core.llm import get_llm
from app.eval.golden import GOLDEN


@dataclass
class Verdict:
    faithfulness: float
    correctness: float


_JUDGE_PROMPT = """你是评测裁判。给定【用户问题】、【参考答案】与【模型回答】，请打分：
- faithfulness（忠实度 0~1）：模型回答是否忠于可验证事实、无编造。
- correctness（正确性 0~1）：模型回答与参考答案意思是否一致。
只输出一个 JSON 对象，形如：{{"faithfulness": 0.9, "correctness": 0.8}}
不要输出任何其它文字。

用户问题：{question}
参考答案：{reference}
模型回答：{answer}
"""


def _parse(text: str) -> Verdict:
    """从裁判输出里解析 {faithfulness, correctness}，容错：提取首个 JSON 对象。"""
    m = re.search(r"\{[^{}]*\"faithfulness\"[^{}]*\}", text, re.DOTALL)
    if m:
        try:
            data = json.loads(m.group(0))
            return Verdict(
                faithfulness=max(0.0, min(1.0, float(data["faithfulness"]))),
                correctness=max(0.0, min(1.0, float(data["correctness"]))),
            )
        except (json.JSONDecodeError, KeyError, ValueError):
            pass
    return Verdict(faithfulness=0.0, correctness=0.0)


async def _judge_one(question: str, reference: str, answer: str) -> Verdict:
    """用 LLM 对单条回答打分。mock 模式退化为关键词匹配（保证零 key 可跑）。

    说明：不用 with_structured_output——DeepSeek 的 OpenAI 兼容端点不支持
    response_format（json mode），用文本 prompt + 正则解析 JSON 更稳妥。
    """
    llm = get_llm()
    from app.config import get_settings
    if get_settings().llm_mock:
        # 退化：参考答案关键词在回答中的比例近似 correctness；faithfulness 取同值。
        hits = sum(1 for kw in reference.split() if kw in answer) if answer else 0
        score = round(min(hits / max(len(reference.split()), 1), 1.0), 2)
        return Verdict(faithfulness=score, correctness=score)

    resp = await llm.ainvoke(
        _JUDGE_PROMPT.format(question=question, reference=reference, answer=answer)
    )
    return _parse(resp.content)


async def evaluate(answers: dict[str, str]) -> dict:
    """对金标集逐条打分，返回平均 faithfulness / correctness 及逐条明细。

    Args:
        answers: {question: 模型回答} 映射（由调用方先跑完检索/生成得到）。
    """
    verdicts: list[Verdict] = []
    per_item: list[dict] = []
    for item in GOLDEN:
        if item["expected_tool"] is not None:
            continue  # 写操作题走工具调用评测，不评生成
        ans = answers.get(item["question"], "")
        v = await _judge_one(item["question"], item["reference"], ans)
        verdicts.append(v)
        per_item.append({"question": item["question"], "faithfulness": v.faithfulness, "correctness": v.correctness})

    n = len(verdicts)
    return {
        "faithfulness": round(sum(v.faithfulness for v in verdicts) / n, 3) if n else 0.0,
        "correctness": round(sum(v.correctness for v in verdicts) / n, 3) if n else 0.0,
        "n": n,
        "per_item": per_item,
    }
