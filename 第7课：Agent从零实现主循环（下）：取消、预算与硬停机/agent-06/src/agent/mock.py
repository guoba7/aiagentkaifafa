from __future__ import annotations

from typing import Any

from .cancel import CancelledError
from .context import estimate_completion_tokens, estimate_prompt_tokens
from .llm import LLMResponse
from .record import TokenUsage
from .types import ToolCall


class MockLLM:
    """无网络、可编排的假 LLM，用于离线演示主循环与跑测试。

    用法：把期望的响应序列传进去，主循环会按顺序弹出。
    """

    def __init__(self, script: list[LLMResponse]):
        self._script = list(script)
        self.calls: list[dict[str, Any]] = []  # 记录每次被调用时的入参，供断言

    def chat(self, messages, tools, deadline=None, timeout=None, token=None) -> LLMResponse:
        self.calls.append(
            {"messages": messages, "tools": tools, "deadline": deadline, "timeout": timeout}
        )
        if token is not None and token.is_cancelled:
            raise CancelledError(token.hard, "mock llm")
        if not self._script:
            return LLMResponse(content="(mock 脚本已耗尽)")
        resp = self._script.pop(0)
        if resp.usage is None:
            prompt = estimate_prompt_tokens(messages)
            completion = estimate_completion_tokens(resp.content, resp.tool_calls)
            resp.usage = TokenUsage(
                prompt_tokens=prompt, completion_tokens=completion, total_tokens=prompt + completion
            )
        return resp

    def abort(self) -> None:
        # mock 无底层连接，硬停无需额外动作
        pass

    @staticmethod
    def tool_call(call_id: str, name: str, arguments: dict) -> LLMResponse:
        return LLMResponse(content=None, tool_calls=[ToolCall(call_id, name, arguments)])

    @staticmethod
    def final(content: str) -> LLMResponse:
        return LLMResponse(content=content, tool_calls=[])
