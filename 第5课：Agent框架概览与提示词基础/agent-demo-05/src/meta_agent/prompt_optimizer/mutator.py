"""提示词变异器：从基础提示词生成 N 个候选变体。"""
from __future__ import annotations

import json
import re

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from ..llm.base import BaseLLMProvider

MUTATOR_SYSTEM = """你是提示词优化专家。根据任务描述和基础提示词，生成若干改进版提示词。
每个版本更清晰、更具体、更能引导模型高质量完成任务。
只返回 JSON 字符串数组，如 ["提示词1", "提示词2"]，不要输出其他内容或代码块标记。"""


def parse_json_list(text: str) -> list[str]:
    text = text.strip()
    try:
        data = json.loads(text)
        if isinstance(data, list):
            return [str(x) for x in data]
    except Exception:
        pass
    m = re.findall(r'"(?:[^"\\]|\\.)*"', text)
    if m:
        return [json.loads(x) for x in m]
    raise ValueError(f"无法解析候选列表: {text[:200]}")


def mutate_prompts(
    base_prompt: str,
    task: str,
    provider: BaseLLMProvider,
    n: int = 3,
    retries: int = 2,
) -> list[str]:
    user = f"任务：{task}\n基础提示词：{base_prompt}\n请生成 {n} 个改进版本。"
    messages = [SystemMessage(content=MUTATOR_SYSTEM), HumanMessage(content=user)]
    for _ in range(retries + 1):
        raw = provider.generate(messages, temperature=0.7)
        try:
            candidates = parse_json_list(raw)
            if candidates:
                return candidates[:n]
        except Exception:
            pass
        messages.append(AIMessage(content=raw))
        messages.append(HumanMessage(content="请只返回 JSON 字符串数组。"))
    # 兜底：基础提示词 + 简单后缀变体
    return [base_prompt] + [
        f"{base_prompt}\n\n请确保回答准确、简洁。" for _ in range(max(0, n - 1))
    ]
