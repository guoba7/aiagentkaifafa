"""数据层口令哈希与常量时间比较示例（教学用途，**不是生产 KMS**）。

提供：

- ``hash_password(password, salt=None, iterations=...)``：使用标准库
  ``hashlib.pbkdf2_hmac``（HMAC-SHA256）派生口令哈希，每次生成随机盐，返回
  自描述字符串 ``pbkdf2_sha256$迭代次数$盐hex$哈希hex``；
- ``verify_password(password, stored_hash)``：解析存储格式、用相同盐和迭代次数
  重新派生，并用 ``hmac.compare_digest`` 做常量时间比较；
- ``constant_time_compare(left, right)``：封装 ``hmac.compare_digest``，支持
  ``str``（UTF-8 编码）与 ``bytes``，避免普通 ``==`` 提前返回造成的计时差异。

教学边界：

- 这些代码用于说明“加盐 + 慢哈希 + 常量时间比较”的基本思想，不能替代专业的
  密钥管理服务（KMS/HSM）或口令存储方案；生产系统应使用 Argon2id、scrypt 或
  bcrypt，并设置足够的迭代/内存成本、速率限制与泄露口令黑名单。
- 本模块只使用合成假口令做实验，不保存、不打印真实口令；``verify_password``
  仅做本地比较，不涉及任何网络或密钥托管服务。
- ``hmac.compare_digest`` 保证比较操作本身不因内容提前返回，但 Python 解释器
  与操作系统并不提供形式化的全流程恒定时间保证。
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
from typing import Optional, Union

__all__ = [
    "ALGORITHM",
    "DEFAULT_ITERATIONS",
    "SALT_BYTES",
    "generate_salt",
    "constant_time_compare",
    "hash_password",
    "verify_password",
]

ALGORITHM = "pbkdf2_sha256"
DEFAULT_ITERATIONS = 200_000
SALT_BYTES = 16
_DERIVED_KEY_BYTES = 32
_MIN_SALT_BYTES = 8
_MAX_ITERATIONS = 2_000_000


def generate_salt(length: int = SALT_BYTES) -> bytes:
    """使用 ``secrets.token_bytes`` 生成密码学安全随机盐。"""
    if isinstance(length, bool) or not isinstance(length, int) or length < _MIN_SALT_BYTES:
        raise ValueError("盐长度必须是不小于 {} 的整数".format(_MIN_SALT_BYTES))
    return secrets.token_bytes(length)


def _derive(password: str, salt: bytes, iterations: int) -> bytes:
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        iterations,
        dklen=_DERIVED_KEY_BYTES,
    )


def hash_password(
    password: str,
    salt: Optional[bytes] = None,
    iterations: int = DEFAULT_ITERATIONS,
) -> str:
    """派生口令哈希并返回 ``pbkdf2_sha256$iterations$salt_hex$hash_hex``。"""
    if not isinstance(password, str):
        raise TypeError("password 必须是 str")
    if (
        isinstance(iterations, bool)
        or not isinstance(iterations, int)
        or not 1 <= iterations <= _MAX_ITERATIONS
    ):
        raise ValueError("iterations 必须在 1..{} 之间".format(_MAX_ITERATIONS))

    if salt is None:
        salt_bytes = generate_salt()
    else:
        if not isinstance(salt, (bytes, bytearray)) or len(salt) < _MIN_SALT_BYTES:
            raise ValueError("salt 必须是不小于 {} 字节的 bytes".format(_MIN_SALT_BYTES))
        salt_bytes = bytes(salt)

    derived = _derive(password, salt_bytes, iterations)
    return "{}${}${}${}".format(
        ALGORITHM, iterations, salt_bytes.hex(), derived.hex()
    )


def constant_time_compare(
    left: Union[str, bytes, bytearray],
    right: Union[str, bytes, bytearray],
) -> bool:
    """用 ``hmac.compare_digest`` 比较两个字符串/字节串，避免计时侧信道。"""
    if isinstance(left, str):
        left_bytes = left.encode("utf-8")
    elif isinstance(left, (bytes, bytearray)):
        left_bytes = bytes(left)
    else:
        return False

    if isinstance(right, str):
        right_bytes = right.encode("utf-8")
    elif isinstance(right, (bytes, bytearray)):
        right_bytes = bytes(right)
    else:
        return False

    return hmac.compare_digest(left_bytes, right_bytes)


def verify_password(password: str, stored_hash: str) -> bool:
    """按存储的自描述格式重新派生并做常量时间比较；格式非法返回 False。"""
    if not isinstance(password, str) or not isinstance(stored_hash, str):
        return False

    parts = stored_hash.split("$")
    if len(parts) != 4:
        return False
    algorithm, iterations_text, salt_hex, hash_hex = parts
    if algorithm != ALGORITHM or not iterations_text.isdigit():
        return False

    try:
        iterations = int(iterations_text, 10)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
    except ValueError:
        return False

    if iterations < 1 or iterations > _MAX_ITERATIONS:
        return False
    if len(salt) < _MIN_SALT_BYTES or not expected:
        return False

    derived = _derive(password, salt, iterations)
    return constant_time_compare(derived, expected)
