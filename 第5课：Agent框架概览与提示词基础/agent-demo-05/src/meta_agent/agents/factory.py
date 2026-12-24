"""子 agent 工厂：规格 → 可调用实例。"""
from __future__ import annotations

from ..llm.base import BaseLLMProvider
from .base_agent import Agent, AgentSpec


def build_agent(spec: AgentSpec, provider: BaseLLMProvider) -> Agent:
    return Agent(spec=spec, provider=provider)
