"""监控层结构化审计日志。

每条审计事件是统一结构的字典，必填字段：

- ``timestamp``：Unix 时间戳（float，秒）；
- ``subject``：主体（谁发起动作，例如 ``alice`` / ``mallory`` / ``monitor``）；
- ``action``：动作标识（例如 ``admin:delete``、``login``）；
- ``result``：结果（例如 ``allowed`` / ``denied`` / ``alert``）。

可选字段 ``detail`` 记录补充说明。事件默认保存在进程内列表中，也支持在构造
``AuditLogger(path=...)`` 时把每条事件以 JSON Lines 追加写入本地文件；课堂
实验应把日志文件放在项目 ``runtime/`` 下的临时目录中。

检索接口 ``by_subject(subject)`` / ``get_events(subject=...)`` 按主体精确过滤，
``count(...)`` 可统计数量。返回的是事件副本，外部修改不会污染内部记录。
"""

from __future__ import annotations

import json
import math
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Union

__all__ = ["AuditLogger"]


def _is_finite_number(value: object) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


class AuditLogger:
    """结构化审计事件记录器（内存列表 + 可选 JSONL 本地文件）。"""

    def __init__(
        self,
        path: Optional[Union[str, Path]] = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._events: List[Dict[str, Any]] = []
        self._path = Path(path) if path is not None else None
        self._clock = clock

    @property
    def path(self) -> Optional[Path]:
        """可选的本地 JSONL 日志文件路径。"""
        return self._path

    def record(
        self,
        subject: str,
        action: str,
        result: str,
        detail: str = "",
        timestamp: Optional[float] = None,
    ) -> Dict[str, Any]:
        """记录一条审计事件并返回其副本。"""
        for field_name, value in (
            ("subject", subject),
            ("action", action),
            ("result", result),
        ):
            if not isinstance(value, str) or not value.strip():
                raise ValueError("{} 必须是非空字符串".format(field_name))

        if timestamp is None:
            timestamp = self._clock()
        if not _is_finite_number(timestamp):
            raise ValueError("timestamp 必须是有限的 Unix 时间戳（秒）")

        event: Dict[str, Any] = {
            "timestamp": float(timestamp),
            "subject": subject,
            "action": action,
            "result": result,
        }
        if detail:
            event["detail"] = str(detail)

        if self._path is not None:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            line = json.dumps(event, ensure_ascii=False, sort_keys=True)
            with self._path.open("a", encoding="utf-8") as handle:
                handle.write(line + "\n")

        self._events.append(event)
        return dict(event)

    def get_events(self, subject: Optional[str] = None) -> List[Dict[str, Any]]:
        """返回全部事件副本；指定 ``subject`` 时只返回该主体的记录。"""
        if subject is None:
            selected = self._events
        else:
            selected = [
                event for event in self._events if event["subject"] == subject
            ]
        return [dict(event) for event in selected]

    def by_subject(self, subject: str) -> List[Dict[str, Any]]:
        """按主体精确检索审计事件（返回副本）。"""
        return self.get_events(subject=subject)

    def count(
        self,
        subject: Optional[str] = None,
        result: Optional[str] = None,
    ) -> int:
        """统计事件数量，可按主体与结果过滤。"""
        events = self.get_events(subject=subject)
        if result is not None:
            events = [event for event in events if event["result"] == result]
        return len(events)

    def clear(self) -> None:
        """清空内存中的事件（不影响已写入的本地文件）。"""
        self._events.clear()

    def __len__(self) -> int:
        return len(self._events)
