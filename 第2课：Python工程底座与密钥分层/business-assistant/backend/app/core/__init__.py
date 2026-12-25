"""运行时编排层：LangGraph 状态机、LLM、工具、领域配置。

这是「引擎」所在，与「领域」（咨询/销售）解耦：
- state.py：节点间流转的状态契约。
- graph.py：状态机（retrieve → plan → [confirm → execute] → generate）。
- llm.py：LLM 客户端（DeepSeek / mock 统一入口，接口先行）。
- tools.py：写操作工具定义（下单/改数据/约时间，需确认）。
- domains.py：领域配置加载（外壳切换）。
"""
