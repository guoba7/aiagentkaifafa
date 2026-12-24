"""Anthropic Claude provider。"""
from __future__ import annotations

from typing import Iterator

from langchain_core.messages import AIMessage, BaseMessage, ToolMessage

from ..config import settings
from .base import BaseLLMProvider, content_to_text, register_provider


@register_provider("anthropic")
class AnthropicProvider(BaseLLMProvider):
    name = "anthropic"

    def __init__(self, model: str | None = None, api_key: str | None = None):
        import anthropic

        self.model = model or settings.anthropic_model
        self._client = anthropic.Anthropic(
            api_key=api_key or settings.anthropic_api_key
        )

    def _to_sdk(self, messages: list[BaseMessage]) -> list[dict]:
        out = []
        for m in messages:
            if isinstance(m, ToolMessage):
                out.append(
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "tool_result",
                                "tool_use_id": m.tool_call_id,
                                "content": content_to_text(m.content),
                            }
                        ],
                    }
                )
            elif isinstance(m, AIMessage) and m.tool_calls:
                blocks = []
                if m.content:
                    blocks.append({"type": "text", "text": content_to_text(m.content)})
                for tc in m.tool_calls:
                    blocks.append(
                        {
                            "type": "tool_use",
                            "id": tc["id"],
                            "name": tc["name"],
                            "input": tc["args"],
                        }
                    )
                out.append({"role": "assistant", "content": blocks})
            else:
                role = "assistant" if isinstance(m, AIMessage) else "user"
                out.append({"role": role, "content": content_to_text(m.content)})
        return out

    def _params(self, kwargs) -> dict:
        return {
            "max_tokens": kwargs.get("max_tokens", 1024),
            "temperature": kwargs.get("temperature", 0.7),
        }

    def generate(self, messages: list[BaseMessage], **kwargs) -> str:
        system, rest = self._split_system(messages)
        resp = self._client.messages.create(
            model=self.model,
            system=system or "You are a helpful assistant.",
            messages=self._to_sdk(rest),
            **self._params(kwargs),
        )
        return "".join(b.text for b in resp.content if b.type == "text")

    def generate_with_tools(
        self, messages: list[BaseMessage], tools: list[dict], **kwargs
    ) -> AIMessage:
        system, rest = self._split_system(messages)
        anthropic_tools = [
            {
                "name": t["name"],
                "description": t["description"],
                "input_schema": t["parameters"],
            }
            for t in tools
        ]
        resp = self._client.messages.create(
            model=self.model,
            system=system or "You are a helpful assistant.",
            messages=self._to_sdk(rest),
            tools=anthropic_tools,
            **self._params(kwargs),
        )
        content_parts = []
        tool_calls = []
        for block in resp.content:
            if block.type == "text":
                content_parts.append(block.text)
            elif block.type == "tool_use":
                tool_calls.append(
                    {"name": block.name, "args": block.input, "id": block.id, "type": "tool_call"}
                )
        return AIMessage(content="".join(content_parts), tool_calls=tool_calls)

    def stream(self, messages: list[BaseMessage], **kwargs) -> Iterator[str]:
        system, rest = self._split_system(messages)
        with self._client.messages.stream(
            model=self.model,
            system=system or "You are a helpful assistant.",
            messages=self._to_sdk(rest),
            **self._params(kwargs),
        ) as stream:
            for text in stream.text_stream:
                yield text
