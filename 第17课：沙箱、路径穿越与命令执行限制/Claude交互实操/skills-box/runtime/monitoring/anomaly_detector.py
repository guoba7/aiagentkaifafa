"""监控层滑动窗口异常检测。

按“主体 + 失败结果”在最近 ``window_seconds`` 秒内做简单计数：当同一主体的
失败/异常动作次数达到或超过 ``threshold`` 时判定为高频异常，``observe`` /
``record`` 返回 ``True`` 作为告警信号。默认窗口 60 秒、阈值 3 次。

失败结果判定（大小写不敏感）：

- 字符串：``failure``、``fail``、``failed``、``denied``、``deny``、``error``、
  ``blocked``、``forbidden``、``unauthorized``、``rejected``；
- 布尔值：``False`` 视为失败，``True`` 不算失败。

时间语义：窗口为闭区间 ``[now - window_seconds, now]``。``observe(event)``
默认以事件自身的 ``timestamp`` 作为评估时刻（事件无时间戳时取当前时间），
也可显式传入 ``now``；``record`` 未给时间戳时使用当前时间。模块不读取真实
网络或文件，纯内存统计。
"""

from __future__ import annotations

import math
import time
from typing import Any, Callable, Dict, FrozenSet, List, Mapping, Optional

__all__ = [
    "DEFAULT_WINDOW_SECONDS",
    "DEFAULT_THRESHOLD",
    "FAILURE_RESULTS",
    "is_failure_result",
    "AnomalyDetector",
]

DEFAULT_WINDOW_SECONDS = 60.0
DEFAULT_THRESHOLD = 3

FAILURE_RESULTS: FrozenSet[str] = frozenset(
    {
        "failure",
        "fail",
        "failed",
        "denied",
        "deny",
        "error",
        "blocked",
        "forbidden",
        "unauthorized",
        "rejected",
    }
)


def _is_finite_number(value: object) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def is_failure_result(result: object) -> bool:
    """判断动作结果是否属于失败/异常。"""
    if isinstance(result, bool):
        return result is False
    if isinstance(result, str):
        return result.strip().lower() in FAILURE_RESULTS
    return False


class AnomalyDetector:
    """基于时间滑动窗口的高频失败检测器。"""

    def __init__(
        self,
        window_seconds: float = DEFAULT_WINDOW_SECONDS,
        threshold: int = DEFAULT_THRESHOLD,
        clock: Callable[[], float] = time.time,
    ) -> None:
        if not _is_finite_number(window_seconds) or float(window_seconds) <= 0:
            raise ValueError("window_seconds 必须是大于 0 的有限数值")
        if isinstance(threshold, bool) or not isinstance(threshold, int) or threshold < 1:
            raise ValueError("threshold 必须是不小于 1 的整数")

        self.window_seconds = float(window_seconds)
        self.threshold = threshold
        self._clock = clock
        self._events: List[Dict[str, Any]] = []

    def _resolve_now(self, now: Optional[float]) -> Optional[float]:
        if now is None:
            now = self._clock()
        if not _is_finite_number(now):
            return None
        return float(now)

    def _add(
        self,
        timestamp: float,
        subject: str,
        action: str,
        result: object,
        now: Optional[float] = None,
    ) -> bool:
        if not _is_finite_number(timestamp):
            raise ValueError("timestamp 必须是有限的 Unix 时间戳（秒）")
        if not isinstance(subject, str) or not subject.strip():
            raise ValueError("subject 必须是非空字符串")
        if not isinstance(action, str) or not action.strip():
            raise ValueError("action 必须是非空字符串")

        event_time = float(timestamp)
        eval_now = event_time if now is None else self._resolve_now(now)
        if eval_now is None:
            raise ValueError("now 必须是有限的 Unix 时间戳（秒）")

        self._events.append(
            {
                "timestamp": event_time,
                "subject": subject,
                "action": action,
                "result": result,
            }
        )
        # 丢弃评估时刻窗口之外的过期事件，避免内存无限增长。
        cutoff = eval_now - self.window_seconds
        self._events = [
            event for event in self._events if event["timestamp"] >= cutoff
        ]
        return self._count_failures(subject, eval_now) >= self.threshold

    def record(
        self,
        subject: str,
        action: str,
        result: object,
        timestamp: Optional[float] = None,
        now: Optional[float] = None,
    ) -> bool:
        """记录一条事件并返回该主体当前是否达到高频失败阈值。"""
        if timestamp is None:
            timestamp = self._clock()
        return self._add(timestamp, subject, action, result, now=now)

    def observe(
        self, event: Mapping[str, Any], now: Optional[float] = None
    ) -> bool:
        """直接消费一条审计事件字典（如 ``AuditLogger.record`` 的返回值）。"""
        if not isinstance(event, Mapping):
            raise TypeError("event 必须是映射（Mapping）")
        timestamp = event.get("timestamp")
        if timestamp is None:
            timestamp = self._clock()
        return self._add(
            timestamp,
            event.get("subject"),
            event.get("action"),
            event.get("result"),
            now=now,
        )

    def _window_events(self, now: float) -> List[Dict[str, Any]]:
        cutoff = now - self.window_seconds
        self._events = [
            event for event in self._events if event["timestamp"] >= cutoff
        ]
        return [
            event for event in self._events if event["timestamp"] <= now
        ]

    def _count_failures(self, subject: str, now: float) -> int:
        return sum(
            1
            for event in self._window_events(now)
            if event["subject"] == subject
            and is_failure_result(event["result"])
        )

    def failure_count(self, subject: str, now: Optional[float] = None) -> int:
        """返回 ``subject`` 在最近窗口内的失败次数。"""
        current = self._resolve_now(now)
        if current is None or not isinstance(subject, str):
            return 0
        return self._count_failures(subject, current)

    def is_anomalous(self, subject: str, now: Optional[float] = None) -> bool:
        """失败次数达到阈值时返回 True。"""
        return self.failure_count(subject, now=now) >= self.threshold

    def recent_events(
        self, subject: Optional[str] = None, now: Optional[float] = None
    ) -> List[Dict[str, Any]]:
        """返回窗口内事件副本（可按主体过滤）。"""
        current = self._resolve_now(now)
        if current is None:
            return []
        events = self._window_events(current)
        if subject is not None:
            events = [event for event in events if event["subject"] == subject]
        return [dict(event) for event in events]
