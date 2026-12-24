"""例 4：工具调用（ToolNode + tools_condition）。

演示 LangGraph：ToolNode + tools_condition 循环。
运行：.venv/bin/python examples/04_tools.py
这里用 mock 脚本化演示循环；换真实模型（ollama 等）即可让模型自主决定调用工具。
"""
from langchain_core.messages import AIMessage

from meta_agent import MetaAgent
from meta_agent.llm import create_provider
from meta_agent.nodes.tools import DEFAULT_TOOLS, calculator, get_current_time


def main() -> None:
    # 直接调用工具
    print("直接调用工具：")
    print("  calculator('2+3*4') =", calculator.invoke({"expression": "2 + 3 * 4"}))
    print("  get_current_time() =", get_current_time.invoke({}))

    # mock 脚本化：第一轮返回 tool_call，第二轮返回最终答案
    provider = create_provider(
        "mock",
        tool_responses=[
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "calculator",
                        "args": {"expression": "2 + 3 * 4"},
                        "id": "call_1",
                        "type": "tool_call",
                    }
                ],
            ),
            AIMessage(content="2 + 3 * 4 的结果是 14"),
        ],
    )
    agent = MetaAgent(provider=provider, tools=DEFAULT_TOOLS)

    print("\n带工具的多轮对话：")
    print("  用户: 帮我算 2 + 3 * 4")
    print("  助手:", agent.chat("帮我算 2 + 3 * 4"))


if __name__ == "__main__":
    main()
