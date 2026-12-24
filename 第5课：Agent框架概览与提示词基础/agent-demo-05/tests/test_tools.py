from langchain_core.messages import AIMessage

from meta_agent import MetaAgent
from meta_agent.llm import create_provider
from meta_agent.nodes.tools import DEFAULT_TOOLS, calculator


def test_calculator_safe_eval():
    assert calculator.invoke({"expression": "2 + 3 * 4"}) == "14"
    assert calculator.invoke({"expression": "10 / 2"}) == "5.0"


def test_tool_calling_loop():
    p = create_provider(
        "mock",
        tool_responses=[
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "calculator",
                        "args": {"expression": "10 / 2"},
                        "id": "c1",
                        "type": "tool_call",
                    }
                ],
            ),
            AIMessage(content="答案是 5.0"),
        ],
    )
    a = MetaAgent(provider=p, tools=DEFAULT_TOOLS)
    reply = a.chat("10 除以 2 等于几")
    assert reply == "答案是 5.0"

    state = a.graph.get_state({"configurable": {"thread_id": "default"}})
    tool_msgs = [m for m in state.values["messages"] if type(m).__name__ == "ToolMessage"]
    assert tool_msgs and tool_msgs[0].content == "5.0"  # 工具被真实执行


def test_without_tools_plain_chat(mock_provider):
    a = MetaAgent(provider=mock_provider)  # 未传 tools，走纯文本路径
    assert "[mock]" in a.chat("你好")
