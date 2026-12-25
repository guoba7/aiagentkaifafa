"""发布物签名校验（防篡改 / 防投毒）。

实现流程：

    sign(data, key)
      └─ HMAC-SHA256 对内容签名，返回 (data, signature)

    verify(data, signature, key)
      └─ 恒时比较签名是否一致

    manifest_sign(files, key)
      └─ 对一组文件生成校验清单（SBOM 的完整性锚点）

用途：安装依赖/发布物前校验完整性，防止传输途中或镜像源被替换为恶意版本。
"""

from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass


def sign(data: bytes, key: bytes) -> bytes:
    """对数据做 HMAC-SHA256 签名。"""
    return hmac.new(key, data, hashlib.sha256).digest()


def verify(data: bytes, signature: bytes, key: bytes) -> bool:
    """校验签名（恒时比较）。"""
    expected = sign(data, key)
    return hmac.compare_digest(expected, signature)


def digest_sha256(data: bytes) -> str:
    """内容哈希（用于校验清单）。"""
    return hashlib.sha256(data).hexdigest()


@dataclass
class ManifestEntry:
    path: str
    sha256: str


def manifest_sign(files: dict[str, bytes]) -> list[ManifestEntry]:
    """为一组文件生成完整性清单（path → sha256）。"""
    return [ManifestEntry(p, digest_sha256(c)) for p, c in files.items()]


def manifest_verify(files: dict[str, bytes], manifest: list[ManifestEntry]) -> list[str]:
    """校验文件清单，返回「不一致」的文件路径列表（空表示全部一致）。"""
    expected = {m.path: m.sha256 for m in manifest}
    mismatched = []
    for path, content in files.items():
        if path not in expected or expected[path] != digest_sha256(content):
            mismatched.append(path)
    return mismatched
