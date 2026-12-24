"""主图装配：StateGraph 节点/边/条件边。

依赖（provider / registry / checkpointer / tools）通过 ``build_graph`` 注入，
便于测试时替换为 mock，并保证 State 内只有可序列化数据。
"""
from __future__ import annotations

from langchain_core.messages import AIMessage
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from .agents import AgentRegistry, AgentSpec
from .llm import create_provider
from .llm.base import BaseLLMProvider, tools_to_schemas
from .nodes.conversation import chat
from .nodes.meta_builder import build_spec
from .nodes.router import route, route_intent
from .prompt_optimizer import optimize
from .state import AgentState


def build_graph(
    provider: BaseLLMProvider | None = None,
    checkpointer=None,
    registry: AgentRegistry | None = None,
    tools=None,
):
    """装配主图。

    ``tools`` 传入 langchain 工具列表时，会话路径启用 ToolNode 循环。
    """
    provider = provider or create_provider()
    registry = registry if registry is not None else AgentRegistry()
    tools = tools or []
    tools_schemas = tools_to_schemas(tools) if tools else None

    def _router(state: AgentState) -> dict:
        return route_intent(state)

    def _conversation(state: AgentState) -> dict:
        return chat(state, provider, tools_schemas)

    def _meta_builder(state: AgentState) -> dict:
        result = build_spec(state, provider)
        registry.register(AgentSpec(**result["agent_spec"]))
        return result

    def _optimizer(state: AgentState) -> dict:
        params = state.get("optimization") or {}
        if not params.get("base_prompt") or not params.get("eval_set"):
            reply = (
                "提示词优化需要结构化参数（base_prompt / task / eval_set）。"
                "请通过 MetaAgent.optimize_prompt() 或 HTTP POST /optimize 调用。"
            )
            return {"reply": reply, "messages": [AIMessage(content=reply)]}
        result = optimize(
            provider,
            params["base_prompt"],
            params.get("task", ""),
            params["eval_set"],
            **params.get("config", {}),
        )
        reply = (
            f"优化完成：最优分数 {result['best_score']:.3f}\n"
            f"最优提示词：{result['best_prompt']}"
        )
        return {
            "optimization_result": result,
            "reply": reply,
            "messages": [AIMessage(content=reply)],
        }

    builder = StateGraph(AgentState)
    builder.add_node("router", _router)
    builder.add_node("conversation", _conversation)
    builder.add_node("meta_builder", _meta_builder)
    builder.add_node("optimizer", _optimizer)

    builder.add_edge(START, "router")
    builder.add_conditional_edges(
        "router",
        route,
        {
            "chat": "conversation",
            "build_agent": "meta_builder",
            "optimize_prompt": "optimizer",
        },
    )
    builder.add_edge("meta_builder", END)
    builder.add_edge("optimizer", END)

    # 会话路径：有工具时走 ToolNode 循环，否则直达 END
    if tools:
        builder.add_node("tools", ToolNode(tools))
        builder.add_conditional_edges(
            "conversation", tools_condition, {"tools": "tools", END: END}
        )
        builder.add_edge("tools", "conversation")
    else:
        builder.add_edge("conversation", END)

    return builder.compile(checkpointer=checkpointer)
