"""例 2：元代理构建子 agent。

演示 LangGraph 概念：conditional edge（意图路由）+ 结构化输出（AgentSpec）
+ 工厂 + 注册表（可复用）。

运行：.venv/bin/python examples/02_build_agent.py
"""
from langchain_core.messages import HumanMessage

from meta_agent.agents import AgentRegistry, build_agent
from meta_agent.graph import build_graph
from meta_agent.llm import create_provider
from meta_agent.memory import create_checkpointer


def main() -> None:
    # mock 脚本化返回：第一次调用返回 JSON 规格，第二次返回翻译结果
    provider = create_provider(
        "mock",
        responses=[
            '{"name": "translator", "role": "技术文档翻译", '
            '"system_prompt": "你是技术文档翻译专家，把中文翻译成英文，保留术语。", '
            '"tools": [], "temperature": 0.3}',
            "Database index",
        ],
    )
    registry = AgentRegistry()
    graph = build_graph(provider, checkpointer=create_checkpointer(), registry=registry)

    result = graph.invoke(
        {"messages": [HumanMessage(content="/build 帮我做一个技术文档翻译 agent")]},
        {"configurable": {"thread_id": "build-demo-1"}},
    )
    print("回复:", result["reply"])
    print("已注册 agent 列表:", registry.list())

    # 复用已构建的子 agent
    spec = registry.get("translator")
    agent = build_agent(spec, provider)
    print("\n复用 translator agent:")
    print("  输入:", "把「数据库索引」翻译成英文")
    print("  输出:", agent.run("把「数据库索引」翻译成英文"))


if __name__ == "__main__":
    main()
