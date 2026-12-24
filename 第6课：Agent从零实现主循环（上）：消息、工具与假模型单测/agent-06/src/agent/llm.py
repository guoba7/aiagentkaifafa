from __future__ import annotations

import json
import time
from typing import Any

import httpx

from .types import Message, ToolCall


class LLMError(Exception):
    pass


class LLMResponse:
    def __init__(self, content: str | None, tool_calls: list[ToolCall] | None = None):
        self.content = content
        self.tool_calls = tool_calls or []

    @property
    def has_tool_calls(self) -> bool:
        return bool(self.tool_calls)


class OpenAICompatClient:
    """裸 HTTP 的 OpenAI 兼容 /chat/completions 客户端，不依赖任何 SDK。

    墙钟时间在此映射为三层 httpx 超时：
      - connect_timeout -> 建立连接
      - idle_timeout     -> read：两次 chunk 之间的空闲超时（区分「慢但在动」与「卡死」）
      - deadline         -> 总墙钟，调用前与流式逐 chunk 检查
    """

    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        stream: bool = True,
        connect_timeout: float = 10.0,
        idle_timeout: float = 30.0,
    ):
        self._model = model
        self._stream = stream
        self._connect_timeout = connect_timeout
        self._idle_timeout = idle_timeout
        base = base_url.rstrip("/")
        self._url = base if base.endswith("/chat/completions") else f"{base}/chat/completions"

        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        self._client = httpx.Client(headers=headers, timeout=self._timeout())

    def _timeout(self) -> httpx.Timeout:
        return httpx.Timeout(
            connect=self._connect_timeout,
            read=self._idle_timeout,
            write=self._connect_timeout,
            pool=self._connect_timeout,
        )

    def chat(
        self,
        messages: list[Message],
        tools: list[dict[str, Any]],
        deadline: float | None = None,
    ) -> LLMResponse:
        if deadline is not None and time.monotonic() >= deadline:
            raise LLMError("deadline exceeded before LLM call")

        payload: dict[str, Any] = {
            "model": self._model,
            "messages": [m.to_wire() for m in messages],
            "tools": tools or None,
            "stream": self._stream,
        }
        if self._stream:
            return self._chat_stream(payload, deadline)

        resp = self._client.post(self._url, json=payload)
        resp.raise_for_status()
        return self._parse_completion(resp.json())

    def _chat_stream(self, payload: dict[str, Any], deadline: float | None) -> LLMResponse:
        content_parts: list[str] = []
        tool_slots: dict[int, dict[str, str]] = {}

        with self._client.stream("POST", self._url, json=payload) as resp:
            resp.raise_for_status()
            for line in resp.iter_lines():
                if deadline is not None and time.monotonic() >= deadline:
                    raise LLMError("deadline exceeded during streaming")
                if not line or not line.startswith("data:"):
                    continue
                data = line[len("data:"):].strip()
                if data == "[DONE]":
                    break
                try:
                    chunk = json.loads(data)
                except json.JSONDecodeError:
                    continue

                delta = (chunk.get("choices") or [{}])[0].get("delta") or {}
                if delta.get("content"):
                    content_parts.append(delta["content"])
                for tc in delta.get("tool_calls") or []:
                    idx = tc.get("index", 0)
                    slot = tool_slots.setdefault(idx, {"id": "", "name": "", "arguments": ""})
                    if tc.get("id"):
                        slot["id"] = tc["id"]
                    fn = tc.get("function") or {}
                    if fn.get("name"):
                        slot["name"] = fn["name"]
                    if fn.get("arguments"):
                        slot["arguments"] += fn["arguments"]

        content = "".join(content_parts) or None
        tool_calls = [
            ToolCall(
                id=s["id"] or f"call_{i}",
                name=s["name"],
                arguments=json.loads(s["arguments"] or "{}"),
            )
            for i, s in enumerate(tool_slots.values())
        ]
        return LLMResponse(content=content, tool_calls=tool_calls)

    def _parse_completion(self, data: dict[str, Any]) -> LLMResponse:
        message = (data.get("choices") or [{}])[0].get("message") or {}
        content = message.get("content")
        tool_calls: list[ToolCall] = []
        for tc in message.get("tool_calls") or []:
            fn = tc.get("function") or {}
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {}
            tool_calls.append(ToolCall(id=tc.get("id", ""), name=fn.get("name", ""), arguments=args))
        return LLMResponse(content=content, tool_calls=tool_calls)

    def close(self) -> None:
        self._client.close()
