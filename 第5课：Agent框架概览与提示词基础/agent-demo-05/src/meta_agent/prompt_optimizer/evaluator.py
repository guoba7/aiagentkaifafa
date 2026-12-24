"""评测集自动打分 + 用候选提示词跑评测样例。"""
from __future__ import annotations

import re

from langchain_core.messages import HumanMessage, SystemMessage

from ..llm.base import BaseLLMProvider


def run_prompt(prompt: str, user_input: str, provider: BaseLLMProvider) -> str:
    """用候选提示词作为 system，跑一个输入，拿到模型输出。"""
    messages = [SystemMessage(content=prompt), HumanMessage(content=user_input)]
    return provider.generate(messages, temperature=0.0)


def _tokens(s: str) -> set[str]:
    s = s.lower()
    return set(re.findall(r"[一-鿿]|[a-z0-9]+", s))


def exact_match_score(output: str, expected: str) -> float:
    return 1.0 if output.strip() == expected.strip() else 0.0


def overlap_score(output: str, expected: str) -> float:
    """token 重叠率（中文按字符、英文按词），比精确匹配更宽容。"""
    a, b = _tokens(output), _tokens(expected)
    if not b:
        return 1.0 if not a else 0.0
    return len(a & b) / len(b)


def auto_score(output: str, expected: str, metric: str = "overlap") -> float:
    if metric == "exact":
        return exact_match_score(output, expected)
    return overlap_score(output, expected)
