"""本地 Ollama provider（直接调 /api/chat，无第三方 SDK 依赖）。"""
from __future__ import annotations

import json
from typing import Iterator

from langchain_core.messages import AIMessage, BaseMessage, ToolMessage

from ..config import settings
from .base import BaseLLMProvider, content_to_text, register_provider


@register_provider("ollama")
class OllamaProvider(BaseLLMProvider):
    name = "ollama"

    def __init__(self, model: str | None = None, base_url: str | None = None):
        import httpx

        self.model = model or settings.ollama_model
        self._base = (base_url or settings.ollama_base_url).rstrip("/")
        self._client = httpx.Client(timeout=None)

    def _to_sdk(self, messages: list[BaseMessage]) -> list[dict]:
        out = []
        for m in messages:
            if isinstance(m, ToolMessage):
                out.append({"role": "tool", "content": content_to_text(m.content)})
            elif isinstance(m, AIMessage) and m.tool_calls:
                out.append(
                    {
                        "role": "assistant",
                        "content": content_to_text(m.content),
                        "tool_calls": [
                            {"function": {"name": tc["name"], "arguments": tc["args"]}}
                            for tc in m.tool_calls
                        ],
                    }
                )
            else:
                role = "assistant" if isinstance(m, AIMessage) else "user"
                out.append({"role": role, "content": content_to_text(m.content)})
        return out

    def _build(self, messages: list[BaseMessage], kwargs) -> dict:
        system, rest = self._split_system(messages)
        sdk = []
        if system:
            sdk.append({"role": "system", "content": system})
        sdk.extend(self._to_sdk(rest))
        return {
            "model": self.model,
            "messages": sdk,
            "stream": kwargs.get("stream", False),
            "options": {"temperature": kwargs.get("temperature", 0.7)},
        }

    def generate(self, messages: list[BaseMessage], **kwargs) -> str:
        payload = self._build(messages, kwargs)
        resp = self._client.post(f"{self._base}/api/chat", json=payload)
        resp.raise_for_status()
        return resp.json()["message"]["content"]

    def generate_with_tools(
        self, messages: list[BaseMessage], tools: list[dict], **kwargs
    ) -> AIMessage:
        payload = self._build(messages, kwargs)
        payload["tools"] = [{"type": "function", "function": t} for t in tools]
        resp = self._client.post(f"{self._base}/api/chat", json=payload)
        resp.raise_for_status()
        msg = resp.json().get("message", {})
        tool_calls = []
        for tc in msg.get("tool_calls", []):
            fn = tc.get("function", {})
            args = fn.get("arguments", {})
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = {}
            tool_calls.append(
                {
                    "name": fn.get("name", ""),
                    "args": args,
                    "id": tc.get("id", ""),
                    "type": "tool_call",
                }
            )
        return AIMessage(content=msg.get("content", ""), tool_calls=tool_calls)

    def stream(self, messages: list[BaseMessage], **kwargs) -> Iterator[str]:
        payload = self._build(messages, {**kwargs, "stream": True})
        with self._client.stream(
            "POST", f"{self._base}/api/chat", json=payload
        ) as resp:
            resp.raise_for_status()
            for line in resp.iter_lines():
                if not line:
                    continue
                data = json.loads(line)
                if data.get("done"):
                    break
                content = data.get("message", {}).get("content", "")
                if content:
                    yield content
