"""意图路由：识别用户输入应走 chat / build_agent / optimize_prompt。"""
from __future__ import annotations

import re

from ..llm.base import content_to_text
from ..state import AgentState

BUILD_VERBS = r"(构建|创建|新建|做一个|帮我做|造一个|搭建)"
AGENT_WORDS = r"(agent|代理|助手|机器人|bot|智能体)"
OPT_VERBS = r"(优化|改进|调优|润色)"
PROMPT_WORDS = r"(提示词|prompt)"


def detect_intent(text: str) -> tuple[str, str]:
    """返回 (intent, requirement)。支持显式命令 + 关键词兜底。"""
    if text.startswith("/build"):
        return "build_agent", text[len("/build"):].strip()
    if text.startswith("/optimize"):
        return "optimize_prompt", text[len("/optimize"):].strip()
    low = text.lower()
    if re.search(BUILD_VERBS, text) and re.search(AGENT_WORDS, low):
        return "build_agent", text
    if re.search(OPT_VERBS, text) and re.search(PROMPT_WORDS, low):
        return "optimize_prompt", text
    return "chat", text


def route_intent(state: AgentState) -> dict:
    messages = state.get("messages", [])
    text = content_to_text(messages[-1].content).strip() if messages else ""
    intent, requirement = detect_intent(text)
    return {"intent": intent, "requirement": requirement}


def route(state: AgentState) -> str:
    return state.get("intent", "chat")
