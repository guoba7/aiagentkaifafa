"""密码学助手：密钥派生 / 消息认证码 / 对称加密。

实现流程：

    密钥派生 derive_key(password, salt)
      └─ PBKDF2-HMAC-SHA256 迭代派生，抗暴力破解

    完整性 hmac_sign / hmac_verify
      └─ HMAC-SHA256 消息认证码，防篡改

    对称加密 encrypt / decrypt
      └─ AES-256-GCM 认证加密（同时保证机密性 + 完整性 + 随机 IV）

注意：Python 标准库不含 AES，GCM 部分依赖第三方 `cryptography`（可选）。
若未安装，encrypt/decrypt 会抛出带明确提示的错误，绝不退化为不安全实现。
密钥派生、HMAC、随机数（secrets）均为纯标准库实现。
"""

from __future__ import annotations

import hashlib
import hmac
import secrets

_ITERATIONS = 200_000


def derive_key(password: str, salt: bytes | None = None, *, iterations: int = _ITERATIONS) -> tuple[bytes, bytes]:
    """PBKDF2 密钥派生：返回 (key, salt)。salt 为 None 时随机生成。"""
    if salt is None:
        salt = secrets.token_bytes(16)
    key = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations)
    return key, salt


def hmac_sign(key: bytes, message: bytes) -> bytes:
    """生成 HMAC 签名。"""
    return hmac.new(key, message, hashlib.sha256).digest()


def hmac_verify(key: bytes, message: bytes, signature: bytes) -> bool:
    """校验 HMAC 签名（恒时比较）。"""
    expected = hmac.new(key, message, hashlib.sha256).digest()
    return hmac.compare_digest(expected, signature)


def generate_secret(nbytes: int = 32) -> bytes:
    """生成密码学强度的随机密钥（secrets 而非 random）。"""
    return secrets.token_bytes(nbytes)


def encrypt(plaintext: bytes, key: bytes) -> bytes:
    """AES-256-GCM 认证加密（需 cryptography 库）。

    返回 nonce(12) + ciphertext + tag(16) 的拼接。
    """
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    except ImportError as exc:  # pragma: no cover - 依赖缺失提示
        raise RuntimeError(
            "对称加密需要安装 cryptography 库：pip install cryptography"
        ) from exc

    nonce = secrets.token_bytes(12)
    aesgcm = AESGCM(key)
    ct = aesgcm.encrypt(nonce, plaintext, None)
    return nonce + ct


def decrypt(blob: bytes, key: bytes) -> bytes:
    """AES-256-GCM 解密（需 cryptography 库）。"""
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError(
            "对称加密需要安装 cryptography 库：pip install cryptography"
        ) from exc

    nonce, ct = blob[:12], blob[12:]
    return AESGCM(key).decrypt(nonce, ct, None)
