from __future__ import annotations

import json
import time
from typing import Any

import httpx

from .cancel import CancelledError, CancellationToken
from .context import (
    estimate_completion_tokens,
    estimate_prompt_tokens,
    naive_token_count,
)
from .record import TokenUsage
from .types import Message, ToolCall


class LLMError(Exception):
    """LLM 调用/解析出错（HTTP 错误、协议异常等）。"""


class LLMTimeoutError(LLMError):
    """单次 LLM 调用超过 per-call 超时。"""


class LLMResponse:
    def __init__(
        self,
        content: str | None,
        tool_calls: list[ToolCall] | None = None,
        usage: TokenUsage | None = None,
    ):
        self.content = content
        self.tool_calls = tool_calls or []
        self.usage = usage

    @property
    def has_tool_calls(self) -> bool:
        return bool(self.tool_calls)


def _estimate_tool_defs_tokens(tools: list[dict[str, Any]] | None) -> int:
    if not tools:
        return 0
    return naive_token_count(json.dumps(tools, ensure_ascii=False))


class OpenAICompatClient:
    """裸 HTTP 的 OpenAI 兼容 /chat/completions 客户端，不依赖任何 SDK。

    墙钟时间在此映射为三层 httpx 超时：
      - connect_timeout -> 建立连接
      - idle_timeout     -> read：两次 chunk 之间的空闲超时（区分「慢但在动」与「卡死」）
      - deadline         -> 总墙钟，调用前与流式逐 chunk 检查
    另有 per-call timeout（单次调用总超时）与 token（取消/停机），逐 chunk 检查。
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
        timeout: float | None = None,
        token: CancellationToken | None = None,
    ) -> LLMResponse:
        start = time.monotonic()
        if token is not None:
            token.throw_if_cancelled("llm call")
        if deadline is not None and start >= deadline:
            raise LLMError("deadline exceeded before LLM call")

        payload: dict[str, Any] = {
            "model": self._model,
            "messages": [m.to_wire() for m in messages],
            "tools": tools or None,
            "stream": self._stream,
        }
        if self._stream:
            return self._chat_stream(payload, messages, tools, deadline, timeout, token, start)

        try:
            resp = self._client.post(self._url, json=payload)
            resp.raise_for_status()
            data = resp.json()
            response = self._parse_completion(data)
            response.usage = self._resolve_usage(
                data.get("usage"), messages, tools, response.content, response.tool_calls
            )
            return response
        except CancelledError:
            raise
        except httpx.HTTPError as exc:
            if token is not None and token.is_cancelled:
                raise CancelledError(token.hard, "llm connection aborted") from None
            raise LLMError(f"LLM HTTP error: {exc}") from exc

    def _chat_stream(
        self,
        payload: dict[str, Any],
        messages: list[Message],
        tools: list[dict[str, Any]],
        deadline: float | None,
        timeout: float | None,
        token: CancellationToken | None,
        start: float,
    ) -> LLMResponse:
        content_parts: list[str] = []
        tool_slots: dict[int, dict[str, str]] = {}
        api_usage: dict[str, Any] | None = None

        try:
            with self._client.stream("POST", self._url, json=payload) as resp:
                resp.raise_for_status()
                for line in resp.iter_lines():
                    if token is not None and token.is_cancelled:
                        raise CancelledError(token.hard, "llm streaming")
                    if deadline is not None and time.monotonic() >= deadline:
                        raise LLMError("deadline exceeded during streaming")
                    if timeout is not None and time.monotonic() - start >= timeout:
                        raise LLMTimeoutError(f"LLM call timeout ({timeout}s)")
                    if not line or not line.startswith("data:"):
                        continue
                    data = line[len("data:"):].strip()
                    if data == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data)
                    except json.JSONDecodeError:
                        continue

                    if isinstance(chunk.get("usage"), dict):
                        api_usage = chunk["usage"]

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
        except CancelledError:
            raise
        except httpx.HTTPError as exc:
            if token is not None and token.is_cancelled:
                raise CancelledError(token.hard, "llm connection aborted") from None
            raise LLMError(f"LLM HTTP error: {exc}") from exc

        content = "".join(content_parts) or None
        tool_calls = [
            ToolCall(
                id=s["id"] or f"call_{i}",
                name=s["name"],
                arguments=json.loads(s["arguments"] or "{}"),
            )
            for i, s in enumerate(tool_slots.values())
        ]
        usage = self._resolve_usage(api_usage, messages, tools, content, tool_calls)
        return LLMResponse(content=content, tool_calls=tool_calls, usage=usage)

    def _resolve_usage(
        self,
        api_usage: dict[str, Any] | None,
        messages: list[Message],
        tools: list[dict[str, Any]],
        content: str | None,
        tool_calls: list[ToolCall],
    ) -> TokenUsage:
        """优先用 API 返回的 usage，缺失时回退到近似估算。"""
        if api_usage:
            return TokenUsage(
                prompt_tokens=api_usage.get("prompt_tokens", 0),
                completion_tokens=api_usage.get("completion_tokens", 0),
                total_tokens=api_usage.get("total_tokens", 0),
            )
        prompt = estimate_prompt_tokens(messages) + _estimate_tool_defs_tokens(tools)
        completion = estimate_completion_tokens(content, tool_calls)
        return TokenUsage(prompt_tokens=prompt, completion_tokens=completion, total_tokens=prompt + completion)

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

    def abort(self) -> None:
        """硬停机钩子：关闭底层 HTTP 连接，中断在途请求（best-effort，可跨线程调用）。"""
        self._client.close()

    def close(self) -> None:
        self._client.close()
