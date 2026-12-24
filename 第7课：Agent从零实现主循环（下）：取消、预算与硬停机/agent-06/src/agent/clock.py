"""时间墙钟。

三层时间预算在整个项目里是这么分工的：
  - 总 deadline       -> 本类（Clock），主循环每轮用 remaining()/expired() 做守卫
  - 单次调用超时       -> llm.py 的 connect 超时 + tools.py 的工具执行超时
  - 流式空闲超时       -> llm.py 的 idle_timeout（映射到 httpx 的 read 超时）
"""

from __future__ import annotations

import time


class Clock:
    """墙钟。基于 time.monotonic()，不受系统时钟调整（NTP/手动改时间）影响。

    注意：不要用 time.time() 计算 deadline，否则系统改时间会导致 deadline 漂移。
    """

    def __init__(self, deadline: float | None = None):
        self._start = time.monotonic()
        self._deadline = self._start + deadline if deadline is not None else None

    @property
    def deadline(self) -> float | None:
        """绝对 deadline（monotonic 时间戳），或 None 表示无限制。"""
        return self._deadline

    def now(self) -> float:
        return time.monotonic()

    def elapsed(self) -> float:
        return self.now() - self._start

    def elapsed_ms(self) -> int:
        return int(self.elapsed() * 1000)

    def remaining(self) -> float | None:
        if self._deadline is None:
            return None
        return max(0.0, self._deadline - self.now())

    def expired(self) -> bool:
        return self._deadline is not None and self.now() >= self._deadline
