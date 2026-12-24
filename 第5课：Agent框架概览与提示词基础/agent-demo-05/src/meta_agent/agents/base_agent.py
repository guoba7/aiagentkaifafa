"""子 agent 的规格（可序列化）与运行时封装。"""
from __future__ import annotations

from pydantic import BaseModel, Field

from langchain_core.messages import HumanMessage, SystemMessage

from ..llm.base import BaseLLMProvider


class AgentSpec(BaseModel):
    """由元代理生成的子 agent 规格（可持久化到注册表）。"""

    name: str
    role: str = ""
    system_prompt: str
    tools: list[str] = Field(default_factory=list)
    temperature: float = 0.7


class Agent:
    """运行时子 agent：spec + provider 绑定。不进入 LangGraph State。"""

    def __init__(self, spec: AgentSpec, provider: BaseLLMProvider):
        self.spec = spec
        self.provider = provider

    def run(self, user_input: str) -> str:
        messages = [
            SystemMessage(content=self.spec.system_prompt),
            HumanMessage(content=user_input),
        ]
        return self.provider.generate(messages, temperature=self.spec.temperature)
