"""OpenAI（及 OpenAI 兼容接口）provider。"""
from __future__ import annotations

import json
from typing import Iterator

from langchain_core.messages import AIMessage, BaseMessage, ToolMessage

from ..config import settings
from .base import BaseLLMProvider, content_to_text, register_provider


@register_provider("openai")
class OpenAIProvider(BaseLLMProvider):
    name = "openai"

    def __init__(
        self,
        model: str | None = None,
        api_key: str | None = None,
        base_url: str | None = None,
    ):
        import openai

        self.model = model or settings.openai_model
        self._client = openai.OpenAI(
            api_key=api_key or settings.openai_api_key,
            base_url=base_url,
        )

    def _to_sdk(self, messages: list[BaseMessage]) -> list[dict]:
        out = []
        for m in messages:
            if isinstance(m, ToolMessage):
                out.append(
                    {
                        "role": "tool",
                        "tool_call_id": m.tool_call_id,
                        "content": content_to_text(m.content),
                    }
                )
            elif isinstance(m, AIMessage) and m.tool_calls:
                out.append(
                    {
                        "role": "assistant",
                        "content": content_to_text(m.content) or None,
                        "tool_calls": [
                            {
                                "id": tc["id"],
                                "type": "function",
                                "function": {
                                    "name": tc["name"],
                                    "arguments": json.dumps(tc["args"], ensure_ascii=False),
                                },
                            }
                            for tc in m.tool_calls
                        ],
                    }
                )
            else:
                role = "assistant" if isinstance(m, AIMessage) else "user"
                out.append({"role": role, "content": content_to_text(m.content)})
        return out

    def _build(self, messages: list[BaseMessage], kwargs) -> list[dict]:
        system, rest = self._split_system(messages)
        sdk = []
        if system:
            sdk.append({"role": "system", "content": system})
        sdk.extend(self._to_sdk(rest))
        return sdk

    def _params(self, kwargs) -> dict:
        return {
            "max_tokens": kwargs.get("max_tokens", 1024),
            "temperature": kwargs.get("temperature", 0.7),
        }

    def generate(self, messages: list[BaseMessage], **kwargs) -> str:
        resp = self._client.chat.completions.create(
            model=self.model,
            messages=self._build(messages, kwargs),
            **self._params(kwargs),
        )
        return resp.choices[0].message.content or ""

    def generate_with_tools(
        self, messages: list[BaseMessage], tools: list[dict], **kwargs
    ) -> AIMessage:
        resp = self._client.chat.completions.create(
            model=self.model,
            messages=self._build(messages, kwargs),
            tools=[{"type": "function", "function": t} for t in tools],
            **self._params(kwargs),
        )
        msg = resp.choices[0].message
        tool_calls = []
        for tc in msg.tool_calls or []:
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            tool_calls.append(
                {"name": tc.function.name, "args": args, "id": tc.id, "type": "tool_call"}
            )
        return AIMessage(content=msg.content or "", tool_calls=tool_calls)

    def stream(self, messages: list[BaseMessage], **kwargs) -> Iterator[str]:
        stream = self._client.chat.completions.create(
            model=self.model,
            messages=self._build(messages, kwargs),
            stream=True,
            **self._params(kwargs),
        )
        for chunk in stream:
            delta = chunk.choices[0].delta.content
            if delta:
                yield delta
