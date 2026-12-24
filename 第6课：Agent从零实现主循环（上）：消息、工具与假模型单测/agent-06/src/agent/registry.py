from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from typing import Any, Protocol

from .types import ToolCall, ToolResult


class Tool(Protocol):
    name: str
    description: str
    parameters: dict[str, Any]

    def run(self, **kwargs: Any) -> str:
        ...


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def definitions(self) -> list[dict[str, Any]]:
        return [
            {
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": t.description,
                    "parameters": t.parameters,
                },
            }
            for t in self._tools.values()
        ]

    def execute(self, call: ToolCall, timeout: float | None = None) -> ToolResult:
        start = time.monotonic()
        tool = self.get(call.name)
        if tool is None:
            return ToolResult(call_id=call.id, name=call.name, error=f"未知工具: {call.name}")

        try:
            output = _run_with_timeout(lambda: tool.run(**call.arguments), timeout)
            return ToolResult(
                call_id=call.id, name=call.name, output=output,
                elapsed_ms=int((time.monotonic() - start) * 1000),
            )
        except FutureTimeout:
            return ToolResult(
                call_id=call.id, name=call.name,
                error=f"工具超时（>{timeout}s）", elapsed_ms=int((time.monotonic() - start) * 1000),
            )
        except Exception as exc:  # noqa: BLE001 工具错误要捕获并回传给模型，让模型自行恢复
            return ToolResult(
                call_id=call.id, name=call.name,
                error=f"{type(exc).__name__}: {exc}", elapsed_ms=int((time.monotonic() - start) * 1000),
            )


def _run_with_timeout(fn, timeout: float | None) -> str:
    """在独立线程执行并施加墙钟超时。

    注意：超时会抛异常，但无法真正杀死已在运行的线程（Python 限制）。
    对于 subprocess 类工具，应在工具内部用 subprocess.run(timeout=...) 保证可中断。
    """
    if timeout is None:
        return fn()
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(fn)
        return future.result(timeout=timeout)
