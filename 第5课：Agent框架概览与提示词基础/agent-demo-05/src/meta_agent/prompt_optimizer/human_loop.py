"""Human-in-the-loop：通过 interrupt 暂停，等待人工评分。

注意：interrupt 需要图以 checkpointer 编译、并以 thread_id 调用，
且通过 ``Command(resume=...)`` 恢复。默认关闭（enable_human=False）。
"""
from __future__ import annotations

from langgraph.types import interrupt


def request_human_rating(prompt: str):
    """暂停并请人类对最优提示词评分（1-5），返回归一化到 0-1 的分数。"""
    rating = interrupt({"prompt": prompt, "message": "请为该提示词评分（1-5）"})
    return float(rating) / 5.0
