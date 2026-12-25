"""认证防护（密码存储与校验）。

实现流程：

    hash_password(plain)
      └─ PBKDF2(plain, salt, iterations) → "pbkdf2$iter$salt$digest"

    verify_password(plain, stored)
      ├─ 从 stored 拆出算法/迭代次数/盐/摘要
      ├─ 用同样参数重算 PBKDF2
      └─ hmac.compare_digest 恒时比较（防时序侧信道）

关键点：
- 绝不存明文；PBKDF2 加盐 + 足够迭代次数使暴力破解成本高。
- 盐随机且每用户独立，防彩虹表。
- 恒时比较防攻击者通过响应时间逐字节猜密码。
"""

from __future__ import annotations

import hashlib
import hmac
import secrets

_ITERATIONS = 100_000
_SEPARATOR = "$"


def hash_password(plain: str, *, iterations: int = _ITERATIONS) -> str:
    """生成密码哈希：pbkdf2$iterations$salt$digest。"""
    salt = secrets.token_hex(16)                      # 每用户随机盐
    digest = hashlib.pbkdf2_hmac(
        "sha256", plain.encode(), bytes.fromhex(salt), iterations
    ).hex()
    return _SEPARATOR.join(["pbkdf2", str(iterations), salt, digest])


def verify_password(plain: str, stored: str) -> bool:
    """校验密码：恒时比较，防时序攻击。"""
    try:
        algo, iterations_s, salt, expected = stored.split(_SEPARATOR)
        if algo != "pbkdf2":
            return False
        iterations = int(iterations_s)
    except (ValueError, AttributeError):
        return False

    actual = hashlib.pbkdf2_hmac(
        "sha256", plain.encode(), bytes.fromhex(salt), iterations
    ).hex()
    # hmac.compare_digest 是 Python 提供的恒时比较，避免 == 的短路径时序泄露
    return hmac.compare_digest(actual, expected)


def generate_token() -> str:
    """生成高熵随机会话令牌（secrets 而非 random）。"""
    return secrets.token_urlsafe(32)
