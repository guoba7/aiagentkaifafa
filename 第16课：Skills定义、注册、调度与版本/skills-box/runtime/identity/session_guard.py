"""会话安全防护。

实现流程：

    issue_session(user_id)
      └─ 生成高熵 token + 记录创建时间 + 过期时间

    validate_session(sid)
      ├─ token 是否存在
      ├─ 是否过期（超时失效）
      └─ 返回会话主体

    rotate_session(old_sid)
      └─ 登录成功后轮换 token，防会话固定（session fixation）

Cookie 属性建议（HttpOnly/Secure/SameSite）以 dict 形式由调用方下发。
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from runtime.identity.auth_guard import generate_token

# 会话有效期（秒）
SESSION_TTL = 1800


@dataclass
class Session:
    sid: str
    user_id: str
    created_at: float = field(default_factory=time.time)


# 内存会话表（生产环境应放 Redis 等服务端存储，而非进程内存）
_STORE: dict[str, Session] = {}


def issue_session(user_id: str) -> Session:
    """签发新会话。"""
    sid = generate_token()
    session = Session(sid=sid, user_id=user_id)
    _STORE[sid] = session
    return session


def validate_session(sid: str) -> Session | None:
    """校验会话：存在 + 未过期。"""
    session = _STORE.get(sid)
    if session is None:
        return None
    if time.time() - session.created_at > SESSION_TTL:
        _STORE.pop(sid, None)  # 过期即清理
        return None
    return session


def rotate_session(old_sid: str) -> Session | None:
    """会话轮换（防会话固定）：销毁旧会话，签发新会话。"""
    old = _STORE.pop(old_sid, None)
    if old is None:
        return None
    return issue_session(old.user_id)


def cookie_attributes() -> dict[str, str]:
    """推荐的安全 Cookie 属性。"""
    return {"HttpOnly": "", "Secure": "", "SameSite": "Lax"}
