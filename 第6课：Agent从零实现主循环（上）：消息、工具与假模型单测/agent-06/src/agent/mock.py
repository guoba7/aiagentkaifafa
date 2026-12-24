from __future__ import annotations

from typing import Any

from .llm import LLMResponse
from .types import ToolCall


class MockLLM:
    """无网络、可编排的假 LLM，用于离线演示主循环与跑测试。

    用法：把期望的响应序列传进去，主循环会按顺序弹出。
    """

    def __init__(self, script: list[LLMResponse]):
        self._script = list(script)
        self.calls: list[dict[str, Any]] = []  # 记录每次被调用时的入参，供断言

    def chat(self, messages, tools, deadline=None) -> LLMResponse:
        self.calls.append({"messages": messages, "tools": tools, "deadline": deadline})
        if not self._script:
            return LLMResponse(content="(mock 脚本已耗尽)")
        return self._script.pop(0)

    @staticmethod
    def tool_call(call_id: str, name: str, arguments: dict) -> LLMResponse:
        return LLMResponse(content=None, tool_calls=[ToolCall(call_id, name, arguments)])

    @staticmethod
    def final(content: str) -> LLMResponse:
        return LLMResponse(content=content, tool_calls=[])
