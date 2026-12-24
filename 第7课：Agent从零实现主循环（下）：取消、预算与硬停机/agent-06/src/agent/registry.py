from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from typing import Any, Callable, Protocol

from .cancel import CancelledError, CancellationToken
from .types import ToolCall, ToolOutcome, ToolResult


class Tool(Protocol):
    name: str
    description: str
    parameters: dict[str, Any]

    def run(self, **kwargs: Any) -> Any:
        ...


def _normalize_outcome(raw: Any) -> tuple[str, Callable[[], None] | None]:
    """把工具返回值归一化为 (output, undo)。普通 str 无逆操作。"""
    if isinstance(raw, ToolOutcome):
        return raw.output, raw.undo
    return raw, None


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

    def execute(
        self,
        call: ToolCall,
        timeout: float | None = None,
        token: CancellationToken | None = None,
    ) -> ToolResult:
        start = time.monotonic()
        if token is not None:
            token.throw_if_cancelled("tool execute")
        tool = self.get(call.name)
        if tool is None:
            return ToolResult(call_id=call.id, name=call.name, error=f"未知工具: {call.name}")

        kwargs = dict(call.arguments)
        # 自管理工具（声明 accepts_timeout/accepts_cancel）直接调用：它们自己负责
        # 超时与取消，并能真正 kill 子进程；否则回退到线程池超时（无法杀线程）。
        self_managed = getattr(tool, "accepts_timeout", False) or getattr(tool, "accepts_cancel", False)

        try:
            if self_managed:
                if getattr(tool, "accepts_timeout", False):
                    kwargs["timeout"] = timeout
                if getattr(tool, "accepts_cancel", False):
                    kwargs["cancel"] = token
                raw = tool.run(**kwargs)
            else:
                raw = _run_with_timeout(lambda: tool.run(**kwargs), timeout)
            output, undo = _normalize_outcome(raw)
            return ToolResult(
                call_id=call.id, name=call.name, output=output, undo=undo,
                elapsed_ms=int((time.monotonic() - start) * 1000),
            )
        except CancelledError:
            raise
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


def _run_with_timeout(fn, timeout: float | None) -> Any:
    """在独立线程执行并施加墙钟超时（仅用于非自管理工具）。

    注意：Python 无法真正杀死线程（GIL 限制）。超时后不 join 线程，让其自行结束；
    对可能永久阻塞的工具（如网络挂载读文件）仍有线程泄漏风险，这类工具应实现
    accepts_timeout / accepts_cancel 自管理生命周期。
    """
    if timeout is None:
        return fn()
    executor = ThreadPoolExecutor(max_workers=1)
    future = executor.submit(fn)
    try:
        return future.result(timeout=timeout)
    finally:
        executor.shutdown(wait=False)
