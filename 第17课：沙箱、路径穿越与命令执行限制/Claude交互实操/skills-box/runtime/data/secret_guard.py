"""数据层敏感文件与敏感内容识别。

提供三个对外原语：

- ``is_secret_filename(name)``：按文件名/路径黑名单判断是否可能存放密钥或凭据，
  例如 ``.env`` / ``.env.*``、``id_rsa``、``id_ed25519``、``*.pem``、``*.key``、
  ``.aws/credentials``、``credentials``、``.netrc`` 等；
- ``shannon_entropy(s)``：计算字符串的香农熵（bit/字符），用于发现类似随机
  令牌、密钥的高熵字符串；
- ``scan_secret_content(text)``：扫描文本中的敏感内容，返回命中的规则标签列表
  （去重，按规则固定顺序）：

  * ``private_key``：PEM / OpenSSH 私钥块（``-----BEGIN ... PRIVATE KEY-----``，
    包含 ``BEGIN PRIVATE KEY`` 与 ``BEGIN OPENSSH PRIVATE KEY``）；
  * ``aws_access_key``：``AKIA`` 等 AWS Access Key ID 前缀（20 位大写字母数字）；
  * ``high_entropy``：长度不少于 20 且香农熵不低于 3.5 bit/字符的连续令牌串。

``find_secret_spans(text)`` 额外暴露命中区间 ``(start, end, label)``，供
``runtime.data.masker`` 复用；高熵规则是启发式检测，可能对长哈希/标识符产生
误报，课堂中按“宁可多脱敏”的原则使用。
"""

from __future__ import annotations

import math
import os
import re
from collections import Counter
from typing import List, Tuple

__all__ = [
    "RULE_PRIVATE_KEY",
    "RULE_AWS_ACCESS_KEY",
    "RULE_HIGH_ENTROPY",
    "SECRET_BASENAMES",
    "SECRET_SUFFIXES",
    "SECRET_PATH_FRAGMENTS",
    "HIGH_ENTROPY_MIN_LENGTH",
    "HIGH_ENTROPY_THRESHOLD",
    "is_secret_filename",
    "shannon_entropy",
    "find_secret_spans",
    "scan_secret_content",
]

RULE_PRIVATE_KEY = "private_key"
RULE_AWS_ACCESS_KEY = "aws_access_key"
RULE_HIGH_ENTROPY = "high_entropy"
_RULE_ORDER = (RULE_PRIVATE_KEY, RULE_AWS_ACCESS_KEY, RULE_HIGH_ENTROPY)

# 文件名黑名单：命中任意一项即视为敏感文件。
SECRET_BASENAMES = frozenset(
    {
        ".env",
        "id_rsa",
        "id_dsa",
        "id_ecdsa",
        "id_ed25519",
        "id_ed25519_sk",
        "credentials",
        ".netrc",
        ".pgpass",
        ".htpasswd",
        ".npmrc",
        ".pypirc",
    }
)
SECRET_SUFFIXES = (
    ".pem",
    ".key",
    ".p12",
    ".pfx",
    ".ppk",
    ".jks",
    ".keystore",
    ".kdbx",
)
SECRET_PATH_FRAGMENTS = (
    ".aws/credentials",
    ".ssh/id_rsa",
    ".ssh/id_dsa",
    ".ssh/id_ecdsa",
    ".ssh/id_ed25519",
)

# 私钥块：优先匹配“BEGIN ... END”整块；缺少 END 时保守地一直匹配到文本末尾。
_PRIVATE_KEY_BLOCK_RE = re.compile(
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----"
    r"[\s\S]*?"
    r"(?:-----END [A-Z0-9 ]*PRIVATE KEY-----|\Z)"
)

# AWS Access Key ID 常见前缀（AKIA 用于长期密钥，ASIA 用于临时凭据等）。
_AWS_ACCESS_KEY_RE = re.compile(
    r"\b(?:AKIA|ASIA|AGPA|AIDA|AROA|AIPA|ANPA|ANVA)[A-Z0-9]{16}\b"
)

# 高熵令牌候选：仅由 base64/hex/URL-safe 常见字符组成，等号只允许出现在末尾填充。
_HIGH_ENTROPY_TOKEN_RE = re.compile(r"[A-Za-z0-9+/_-]{20,}={0,2}")

HIGH_ENTROPY_MIN_LENGTH = 20
HIGH_ENTROPY_THRESHOLD = 3.5


def is_secret_filename(name: object) -> bool:
    """文件名或路径命中敏感文件黑名单时返回 True（大小写不敏感）。"""
    try:
        raw = os.fsdecode(os.fspath(name))
    except TypeError:
        return False
    if not raw:
        return False

    normalized = raw.replace("\\", "/").strip()
    while normalized.endswith("/"):
        normalized = normalized[:-1]
    if not normalized:
        return False

    lowered = normalized.lower()
    segments = [segment for segment in lowered.split("/") if segment]
    if not segments:
        return False
    basename = segments[-1]

    if basename == ".env" or basename.startswith(".env."):
        return True
    if basename in SECRET_BASENAMES:
        return True
    if any(basename.endswith(suffix) for suffix in SECRET_SUFFIXES):
        return True

    joined = "/".join(segments)
    if any(fragment in joined for fragment in SECRET_PATH_FRAGMENTS):
        return True
    return False


def shannon_entropy(s: str) -> float:
    """返回字符串的香农熵（bit/字符）；空串或非字符串返回 0.0。"""
    if not isinstance(s, str) or not s:
        return 0.0
    length = len(s)
    entropy = 0.0
    for count in Counter(s).values():
        probability = count / length
        entropy -= probability * math.log2(probability)
    return entropy


def _overlaps(start: int, end: int, spans: List[Tuple[int, int, str]]) -> bool:
    return any(start < other_end and end > other_start for other_start, other_end, _ in spans)


def find_secret_spans(text: object) -> List[Tuple[int, int, str]]:
    """返回 ``[(start, end, label), ...]``，按起始位置排序，区间可能覆盖多行。"""
    if not isinstance(text, str) or not text:
        return []

    spans: List[Tuple[int, int, str]] = []

    for match in _PRIVATE_KEY_BLOCK_RE.finditer(text):
        spans.append((match.start(), match.end(), RULE_PRIVATE_KEY))

    for match in _AWS_ACCESS_KEY_RE.finditer(text):
        if not _overlaps(match.start(), match.end(), spans):
            spans.append((match.start(), match.end(), RULE_AWS_ACCESS_KEY))

    for match in _HIGH_ENTROPY_TOKEN_RE.finditer(text):
        token = match.group(0)
        if len(token) < HIGH_ENTROPY_MIN_LENGTH:
            continue
        if _overlaps(match.start(), match.end(), spans):
            continue
        if shannon_entropy(token) >= HIGH_ENTROPY_THRESHOLD:
            spans.append((match.start(), match.end(), RULE_HIGH_ENTROPY))

    spans.sort(key=lambda item: (item[0], item[1]))
    return spans


def scan_secret_content(text: object) -> List[str]:
    """扫描文本并返回命中的规则标签列表（去重，按固定规则顺序）。"""
    labels = {label for _, _, label in find_secret_spans(text)}
    return [label for label in _RULE_ORDER if label in labels]
