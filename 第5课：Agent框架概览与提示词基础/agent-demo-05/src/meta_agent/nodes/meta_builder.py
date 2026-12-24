"""元代理节点：把需求描述转成 AgentSpec（结构化输出 + 重试 + 降级）。"""
from __future__ import annotations

import json
import re

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from ..agents.base_agent import AgentSpec
from ..llm.base import BaseLLMProvider
from ..state import AgentState

META_SYSTEM = """你是 agent 架构师。根据用户需求，输出一个 JSON 规格，字段：
- name: 小写英文名（如 "translator"）
- role: 一句话角色描述
- system_prompt: 给该 agent 的系统提示词
- tools: 可选工具名列表（字符串数组）
- temperature: 0.0~1.0 的小数
只输出 JSON 对象，不要输出其他文字或代码块标记。"""


def _parse_spec(text: str) -> AgentSpec:
    text = text.strip()
    try:
        return AgentSpec(**json.loads(text))
    except Exception:
        m = re.search(r"\{.*\}", text, re.DOTALL)
        if not m:
            raise ValueError(f"无法解析 JSON: {text[:200]}")
        return AgentSpec(**json.loads(m.group(0)))


def build_spec(state: AgentState, provider: BaseLLMProvider, retries: int = 2) -> dict:
    requirement = state.get("requirement", "")
    messages = [
        SystemMessage(content=META_SYSTEM),
        HumanMessage(content=requirement),
    ]
    last_err = None
    for _ in range(retries + 1):
        raw = provider.generate(messages, temperature=0.2)
        try:
            spec = _parse_spec(raw)
            reply = f"已构建 agent「{spec.name}」（{spec.role}）"
            return {
                "agent_spec": spec.model_dump(),
                "reply": reply,
                "messages": [AIMessage(content=reply)],
            }
        except Exception as e:  # 结构化输出不稳定 → 重试
            last_err = e
            messages.append(AIMessage(content=raw))
            messages.append(HumanMessage(content="上次输出无法解析，请只输出合法 JSON（不要 ``` 包裹）。"))
    fallback = AgentSpec(name="assistant", role="通用助手", system_prompt=requirement)
    reply = f"多次解析失败，已降级为通用助手「assistant」（原因：{last_err}）"
    return {
        "agent_spec": fallback.model_dump(),
        "reply": reply,
        "messages": [AIMessage(content=reply)],
    }
