"""供应链层制品摘要校验示例（基于 ``hashlib``，教学用途）。

提供：

- ``compute_digest(data, algorithm="sha256")``：计算字节串/字符串的十六进制摘要；
- ``compute_file_digest(path, algorithm="sha256")``：流式读取文件计算摘要；
- ``verify_digest(data, expected, algorithm="sha256")``：把摘要与期望值做常量
  时间比较（``hmac.compare_digest``）；
- ``verify_file_digest(path, expected, algorithm="sha256")``：校验文件摘要。

期望摘要可写成裸十六进制串，或带算法前缀的 ``sha256:<hex>`` /
``sha256=<hex>``。仅支持 ``sha256``、``sha384``、``sha512``，不接受 md5/sha1。

**重要边界：这不是完整签名验证。** 摘要校验只能证明“拿到的字节与期望摘要
一致”，无法证明发布者身份或来源可信：攻击者若能同时替换制品与摘要，就能
绕过校验。生产供应链应使用数字签名（如 minisign、GPG、Sigstore/cosign）、
公钥信任根、透明日志与来源证明（provenance）；本模块只演示完整性校验的
基础构件，不联网、不管理密钥，也不替代专业验签库。
"""

from __future__ import annotations

import hashlib
import hmac
from pathlib import Path
from typing import Optional, Union

__all__ = [
    "SUPPORTED_ALGORITHMS",
    "compute_digest",
    "compute_file_digest",
    "verify_digest",
    "verify_file_digest",
]

SUPPORTED_ALGORITHMS = ("sha256", "sha384", "sha512")
DataInput = Union[bytes, bytearray, memoryview, str]


def _check_algorithm(algorithm: object) -> str:
    if algorithm not in SUPPORTED_ALGORITHMS:
        raise ValueError(
            "仅支持摘要算法：{}".format("、".join(SUPPORTED_ALGORITHMS))
        )
    return str(algorithm)


def _to_bytes(data: DataInput) -> bytes:
    if isinstance(data, str):
        return data.encode("utf-8")
    if isinstance(data, (bytes, bytearray, memoryview)):
        return bytes(data)
    raise TypeError("data 必须是 bytes、bytearray、memoryview 或 str")


def compute_digest(data: DataInput, algorithm: str = "sha256") -> str:
    """返回 ``data`` 的十六进制摘要（小写）。"""
    algo = _check_algorithm(algorithm)
    hasher = hashlib.new(algo)
    hasher.update(_to_bytes(data))
    return hasher.hexdigest()


def compute_file_digest(
    path: Union[str, Path],
    algorithm: str = "sha256",
    chunk_size: int = 65536,
) -> str:
    """流式读取文件并返回十六进制摘要。"""
    algo = _check_algorithm(algorithm)
    if isinstance(chunk_size, bool) or not isinstance(chunk_size, int) or chunk_size <= 0:
        raise ValueError("chunk_size 必须是正整数")
    hasher = hashlib.new(algo)
    with open(path, "rb") as handle:
        while True:
            chunk = handle.read(chunk_size)
            if not chunk:
                break
            hasher.update(chunk)
    return hasher.hexdigest()


def _parse_expected_hex(expected: object, algorithm: str) -> Optional[str]:
    """解析期望摘要为小写十六进制串；格式或长度不合法返回 None。"""
    if not isinstance(expected, str):
        return None
    text = expected.strip().lower()
    if not text:
        return None

    hex_part = text
    for separator in ("=", ":"):
        if separator in text:
            prefix, rest = text.split(separator, 1)
            if prefix.strip() != algorithm:
                return None
            hex_part = rest.strip()
            break

    expected_length = hashlib.new(algorithm).digest_size * 2
    if len(hex_part) != expected_length:
        return None
    if any(char not in "0123456789abcdef" for char in hex_part):
        return None
    return hex_part


def verify_digest(
    data: DataInput,
    expected: object,
    algorithm: str = "sha256",
) -> bool:
    """校验 ``data`` 的摘要是否与 ``expected`` 一致（常量时间比较）。"""
    if algorithm not in SUPPORTED_ALGORITHMS:
        return False
    algo = _check_algorithm(algorithm)
    expected_hex = _parse_expected_hex(expected, algo)
    if expected_hex is None:
        return False
    try:
        actual_hex = compute_digest(data, algo)
    except (TypeError, ValueError):
        return False
    return hmac.compare_digest(actual_hex, expected_hex)


def verify_file_digest(
    path: Union[str, Path],
    expected: object,
    algorithm: str = "sha256",
) -> bool:
    """校验文件摘要；算法/期望格式非法或文件不可读时返回 False。"""
    if algorithm not in SUPPORTED_ALGORITHMS:
        return False
    algo = _check_algorithm(algorithm)
    expected_hex = _parse_expected_hex(expected, algo)
    if expected_hex is None:
        return False
    try:
        actual_hex = compute_file_digest(path, algo)
    except (OSError, TypeError, ValueError):
        return False
    return hmac.compare_digest(actual_hex, expected_hex)
