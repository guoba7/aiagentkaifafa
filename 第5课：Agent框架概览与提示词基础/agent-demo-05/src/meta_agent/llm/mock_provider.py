"""Mock provider：无需 API key，用于示例与测试。

- ``responses``：文本脚本（按调用顺序出队），否则回显最后一条用户消息。
- ``tool_responses``：AIMessage 脚本（用于测试工具调用循环）。
"""
from __future__ import annotations

from typing import Iterator

from langchain_core.messages import AIMessage, BaseMessage

from .base import BaseLLMProvider, content_to_text, register_provider


@register_provider("mock")
class MockProvider(BaseLLMProvider):
    name = "mock"

    def __init__(
        self,
        responses: list[str] | None = None,
        tool_responses: list[AIMessage] | None = None,
        **kwargs,
    ):
        self._responses = list(responses) if responses else []
        self._tool_responses = list(tool_responses) if tool_responses else []

    def generate(self, messages: list[BaseMessage], **kwargs) -> str:
        if self._responses:
            return self._responses.pop(0)
        last = messages[-1]
        return f"[mock] 收到: {content_to_text(last.content)}"

    def generate_with_tools(
        self, messages: list[BaseMessage], tools: list[dict], **kwargs
    ) -> AIMessage:
        if self._tool_responses:
            return self._tool_responses.pop(0)
        return AIMessage(content=self.generate(messages, **kwargs))

    def stream(self, messages: list[BaseMessage], **kwargs) -> Iterator[str]:
        text = self.generate(messages, **kwargs)
        for chunk in text.split(" "):
            yield chunk + " "
