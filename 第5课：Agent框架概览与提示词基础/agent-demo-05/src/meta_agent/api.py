"""公共 API 层：MetaAgent facade（SDK 入口）。

对外只暴露普通 Python 方法，调用方无需了解 LangGraph 细节。
第三方通过 ``pip install .`` 后 ``from meta_agent import MetaAgent`` 使用。
"""
from __future__ import annotations

from typing import Iterator

from langchain_core.messages import HumanMessage

from .agents import AgentRegistry, AgentSpec, build_agent
from .graph import build_graph
from .llm import create_provider
from .llm.base import BaseLLMProvider
from .memory import create_checkpointer
from .prompt_optimizer import optimize


class MetaAgent:
    def __init__(
        self,
        provider: BaseLLMProvider | None = None,
        checkpointer=None,
        registry: AgentRegistry | None = None,
        sqlite_path: str | None = None,
        tools=None,
    ):
        self.provider = provider if provider is not None else create_provider()
        self.registry = registry if registry is not None else AgentRegistry()
        self.checkpointer = (
            checkpointer if checkpointer is not None else create_checkpointer(sqlite_path)
        )
        self.tools = tools
        self.graph = build_graph(
            self.provider, self.checkpointer, self.registry, tools
        )

    def chat(self, message: str, thread_id: str = "default") -> str:
        result = self.graph.invoke(
            {"messages": [HumanMessage(content=message)]},
            {"configurable": {"thread_id": thread_id}},
        )
        return result["reply"]

    def stream_chat(self, message: str, thread_id: str = "default") -> Iterator[str]:
        for chunk in self.graph.stream(
            {"messages": [HumanMessage(content=message)]},
            {"configurable": {"thread_id": thread_id}},
            stream_mode="custom",
        ):
            yield chunk

    def build_agent(self, requirement: str, thread_id: str = "default") -> AgentSpec:
        result = self.graph.invoke(
            {"messages": [HumanMessage(content=f"/build {requirement}")]},
            {"configurable": {"thread_id": thread_id}},
        )
        return AgentSpec(**result["agent_spec"])

    def optimize_prompt(
        self,
        base_prompt: str,
        task: str = "",
        eval_set: list[dict] | None = None,
        **kwargs,
    ) -> dict:
        return optimize(self.provider, base_prompt, task, eval_set or [], **kwargs)

    def invoke_agent(self, name: str, user_input: str) -> str:
        spec = self.registry.get(name)
        if spec is None:
            raise ValueError(f"未找到 agent: {name!r}，已注册: {self.registry.list()}")
        return build_agent(spec, self.provider).run(user_input)

    def list_agents(self) -> list[str]:
        return self.registry.list()
