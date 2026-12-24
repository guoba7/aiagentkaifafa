"""LLM-as-Judge：用另一个模型给候选输出打分（多次取均值抑制偏见）。"""
from __future__ import annotations

import re

from langchain_core.messages import HumanMessage, SystemMessage

from ..llm.base import BaseLLMProvider

JUDGE_SYSTEM = """你是严格的评测员。给定任务、输入、模型输出和参考答案，给模型输出质量打分。
分数是 0.0 到 1.0 之间的小数（1.0 = 完全正确/高质量）。只输出一个数字。"""


def parse_score(text: str) -> float:
    m = re.search(r"(\d+(?:\.\d+)?)", text)
    if not m:
        return 0.0
    return max(0.0, min(1.0, float(m.group(1))))


def judge_score(
    task: str,
    user_input: str,
    output: str,
    expected: str,
    provider: BaseLLMProvider,
    passes: int = 1,
) -> float:
    user = (
        f"任务：{task}\n输入：{user_input}\n模型输出：{output}\n参考答案：{expected}"
    )
    scores = []
    for _ in range(passes):
        messages = [SystemMessage(content=JUDGE_SYSTEM), HumanMessage(content=user)]
        raw = provider.generate(messages, temperature=0.0)
        scores.append(parse_score(raw))
    return sum(scores) / len(scores)
