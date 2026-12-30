"""身份层会话有效期校验与过期判定（基于 Unix 时间戳，单位：秒）。

会话是一个映射（``Mapping``），至少包含：

- ``issued_at``：签发时间戳（int/float，有限数值，不能是 bool/NaN）；
- ``expires_at``：过期时间戳（int/float，有限数值）。

有效条件：``issued_at <= now < expires_at``，且 ``expires_at > issued_at``。
``now`` 可显式传入，便于课堂与单元测试做确定性验证；不传时取当前时间。
任何字段缺失、类型错误、时间窗口非法或已经到达/超过过期时间，都按无效处理
（默认拒绝）。本模块只负责时间窗口判断，不负责令牌格式或权限校验。
"""

from __future__ import annotations

import math
import time
from typing import Mapping, Optional, Tuple

__all__ = [
    "DEFAULT_TTL_SECONDS",
    "current_timestamp",
    "create_session_window",
    "is_expired",
    "session_expired",
    "is_session_valid",
    "remaining_ttl",
]

DEFAULT_TTL_SECONDS = 3600.0


def _is_timestamp(value: object) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _resolve_now(now: Optional[float]) -> Optional[float]:
    if now is None:
        return time.time()
    if not _is_timestamp(now):
        return None
    return float(now)


def current_timestamp() -> float:
    """返回当前 Unix 时间戳（秒）。"""
    return time.time()


def create_session_window(
    ttl_seconds: float = DEFAULT_TTL_SECONDS,
    now: Optional[float] = None,
) -> Tuple[float, float]:
    """生成 ``(issued_at, expires_at)``；``ttl_seconds`` 必须为正有限数值。"""
    if not _is_timestamp(ttl_seconds) or float(ttl_seconds) <= 0:
        raise ValueError("ttl_seconds 必须是大于 0 的有限数值")
    issued_at = _resolve_now(now)
    if issued_at is None:
        raise ValueError("now 必须是有限的 Unix 时间戳")
    ttl = float(ttl_seconds)
    return issued_at, issued_at + ttl


def is_expired(expires_at: object, now: Optional[float] = None) -> bool:
    """判断过期时间戳是否已到期；时间戳非法或 ``now`` 非法时按已过期处理。"""
    current = _resolve_now(now)
    if current is None or not _is_timestamp(expires_at):
        return True
    return current >= float(expires_at)


def session_expired(session: object, now: Optional[float] = None) -> bool:
    """从会话中读取 ``expires_at`` 做过期判定；结构非法时返回 True（默认拒绝）。"""
    if not isinstance(session, Mapping):
        return True
    return is_expired(session.get("expires_at"), now=now)


def is_session_valid(session: object, now: Optional[float] = None) -> bool:
    """校验会话时间窗口：必须已签发且尚未过期。"""
    if not isinstance(session, Mapping):
        return False

    issued_at = session.get("issued_at")
    expires_at = session.get("expires_at")
    if not _is_timestamp(issued_at) or not _is_timestamp(expires_at):
        return False

    current = _resolve_now(now)
    if current is None:
        return False

    issued = float(issued_at)
    expires = float(expires_at)
    if expires <= issued:
        return False
    return issued <= current < expires


def remaining_ttl(session: object, now: Optional[float] = None) -> float:
    """返回会话剩余有效秒数；无效或已过期返回 0.0。"""
    if not isinstance(session, Mapping):
        return 0.0
    current = _resolve_now(now)
    if current is None:
        return 0.0
    if not is_session_valid(session, now=current):
        return 0.0
    expires_at = session.get("expires_at")
    if not _is_timestamp(expires_at):
        return 0.0
    return max(0.0, float(expires_at) - current)
