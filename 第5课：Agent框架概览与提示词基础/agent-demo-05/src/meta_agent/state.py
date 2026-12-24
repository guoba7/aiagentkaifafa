"""LangGraph State 定义。

注意：状态内只放可序列化数据（规避 checkpointer 序列化崩溃），
provider / 回调等运行时对象通过 ``build_graph`` 注入，不进入 State。
"""
from __future__ import annotations

from typing import Annotated, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class AgentState(TypedDict, total=False):
    # 会话：add_messages reducer 自动累加历史
    messages: Annotated[list[BaseMessage], add_messages]

    # 路由：当前意图 chat / build_agent / optimize_prompt
    intent: str

    # 元代理：用户对子 agent 的需求描述 + 生成的规格（序列化 dict）
    requirement: str
    agent_spec: dict

    # 提示词优化：请求参数 + 结果（序列化 dict）
    optimization: dict
    optimization_result: dict

    # 最终回复文本（供 facade / UI 直接取用）
    reply: str
