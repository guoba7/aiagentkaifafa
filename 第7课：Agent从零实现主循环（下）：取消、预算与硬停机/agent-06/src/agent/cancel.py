"""取消原语：CancellationToken + CancelledError。

统一主循环、LLM 调用、工具执行的取消/停机信号。线程安全，可被外部线程触发。
软停机（cancel）与硬停机（hard_stop）共用同一个 token，hard 一旦置位不可降级。
"""

from __future__ import annotations

import threading


class CancelledError(Exception):
    """取消/停机信号抛出时使用。

    hard=True 表示硬停机（需强杀在途操作）；detail 记录取消发生在哪个环节，
    供上层生成更具体的停机说明。
    """

    def __init__(self, hard: bool = False, detail: str = ""):
        self.hard = hard
        self.detail = detail
        super().__init__("hard stop" if hard else "cancelled")


class CancellationToken:
    def __init__(self) -> None:
        self._event = threading.Event()
        self._hard = False
        self._lock = threading.Lock()

    @property
    def is_cancelled(self) -> bool:
        return self._event.is_set()

    @property
    def hard(self) -> bool:
        return self._hard

    def cancel(self, hard: bool = False) -> None:
        """置位取消。hard 一旦为 True 则永久保持（软→硬单向升级）。"""
        with self._lock:
            if hard:
                self._hard = True
            self._event.set()

    def throw_if_cancelled(self, detail: str = "") -> None:
        if self.is_cancelled:
            raise CancelledError(self._hard, detail)

    def wait(self, timeout: float | None = None) -> bool:
        """可中断等待：返回 True 表示在 timeout 内被取消。用于把阻塞等待变成可取消。"""
        return self._event.wait(timeout)
