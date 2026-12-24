"""会话节点：把消息交给 provider，追加 AI 回复（支持流式与工具调用）。"""
from __future__ import annotations

from langchain_core.messages import AIMessage
from langgraph.config import get_stream_writer

from ..llm.base import BaseLLMProvider
from ..state import AgentState


def chat(state: AgentState, provider: BaseLLMProvider, tools_schemas: list[dict] | None = None) -> dict:
    """会话节点。

    - 传入 ``tools_schemas`` 时走工具调用路径（非流式，可能返回 tool_calls）。
    - 否则走纯文本流式路径。
    """
    messages = state.get("messages", [])
    writer = get_stream_writer()

    if tools_schemas:
        ai_message = provider.generate_with_tools(messages, tools_schemas)
        if not ai_message.tool_calls and ai_message.content:
            writer(ai_message.content)
        reply = ai_message.content if not ai_message.tool_calls else ""
        return {"messages": [ai_message], "reply": reply}

    parts: list[str] = []
    for chunk in provider.stream(messages):
        parts.append(chunk)
        writer(chunk)
    reply = "".join(parts).strip()
    return {"messages": [AIMessage(content=reply)], "reply": reply}
