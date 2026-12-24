"""例 1：基础多轮会话（checkpointer 记忆）。

演示 LangGraph 概念：StateGraph + State + checkpointer + thread。

运行：.venv/bin/python examples/01_conversation.py
默认用 deepseek（需在 .env 配置 DEEPSEEK_API_KEY）；
无 key 时改传 create_provider("mock") 快速预览。
"""
from langchain_core.messages import HumanMessage

from meta_agent.graph import build_graph
from meta_agent.llm import create_provider
from meta_agent.memory import create_checkpointer


def main() -> None:
    provider = create_provider()  # 默认 deepseek（需 DEEPSEEK_API_KEY）；可传 "mock"/"ollama"/"anthropic"/"openai"
    graph = build_graph(provider, checkpointer=create_checkpointer())

    # 同一个 thread_id = 同一段记忆
    config = {"configurable": {"thread_id": "demo-1"}}

    turns = ["你好，我叫小明。", "我刚才说我叫什么名字？", "帮我记住：我喜欢喝咖啡。"]

    for user_msg in turns:
        result = graph.invoke({"messages": [HumanMessage(content=user_msg)]}, config)
        print(f"用户: {user_msg}")
        print(f"助手: {result['messages'][-1].content}\n")

    # 展示 checkpointer 累积的完整消息历史
    print("=" * 40)
    print("该 thread 的完整历史（共", len(result["messages"]), "条消息）：")
    for m in result["messages"]:
        role = "用户" if isinstance(m, HumanMessage) else "助手"
        print(f"  [{role}] {m.content}")

    # 新 thread_id = 全新记忆
    fresh = graph.invoke(
        {"messages": [HumanMessage(content="我叫什么？")]},
        {"configurable": {"thread_id": "demo-2"}},
    )
    print("\n新 thread（demo-2）问同样问题，助手无历史：", fresh["messages"][-1].content)


if __name__ == "__main__":
    main()
