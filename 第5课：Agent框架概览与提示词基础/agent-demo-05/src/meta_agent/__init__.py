"""Meta-Agent：LangGraph 学习项目。

对外暴露公共 API（SDK 入口），调用方无需了解 LangGraph 细节。

用法：
    from meta_agent import MetaAgent
    agent = MetaAgent()
    agent.chat("你好")
    agent.build_agent("做一个翻译 agent")
    agent.optimize_prompt(base_prompt, task, eval_set)
"""

from .api import MetaAgent

__version__ = "0.1.0"

__all__ = ["MetaAgent"]
