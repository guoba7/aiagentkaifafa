"""系统层文件系统防护原语。

对外契约（与 ``labs/system/path_traversal.py``、``labs/system/symlink.py``、
``labs/application/upload.py`` 保持一致）：

- ``normalize(path)``：返回 ``os.path.realpath`` 生成的规范化绝对路径，
  解析 ``..``、``.`` 与符号链接。
- ``resolve_against_root(path, root)``：返回解析后仍位于 ``root`` 内的规范化
  绝对路径；任何越界输入返回 ``None``，不抛出路径越界异常。
- ``safe_read(path, root)``：先调用 ``resolve_against_root``。被拒绝时返回
  ``None``；通过校验后以 UTF-8 读取文本（无法解码的字节用替换字符），文件
  不存在、是目录或无权限等 I/O 错误照常抛出 ``OSError``。

防护规则：

1. 相对路径基于 ``root`` 拼接；绝对路径只有在解析后仍位于 ``root`` 内才允许，
   指向 ``root`` 之外（如 ``/etc/passwd``）一律返回 ``None``。
2. 通过 ``os.path.realpath`` 解析全部软链，再用 ``os.path.commonpath`` 判断
   规范化结果是否仍在 ``root`` 内；因此 ``../`` 穿越与“root 内软链指向 root
   外”都会被拦截。
3. 对原始输入和逐层 URL 解码后的结果分别做同样的边界检查：只要任意一层会
   逃出 ``root`` 就拒绝，防止调用链漏做 URL 解码（例如 ``%2e%2e%2f`` 或
   ``..%2f``）。返回值始终是原始路径对应的规范化路径，而不是解码后的路径。
4. 含 NUL 字节或空路径的输入直接拒绝。

限制：本模块只做路径解析层的静态边界校验，不解决检查与打开之间的并发替换
（TOCTOU）问题；生产环境还需要配合 ``O_NOFOLLOW``、目录文件描述符等机制。
"""

from __future__ import annotations

import os
import urllib.parse
from typing import Optional, Union

__all__ = ["normalize", "resolve_against_root", "safe_read"]

PathLike = Union[str, os.PathLike]

# 最多连续探测三层 URL 编码，足以覆盖常见的单层/双重编码绕过。
_MAX_URL_DECODE_ROUNDS = 3


def normalize(path: PathLike) -> str:
    """返回 ``path`` 的规范化绝对路径（解析 ``..`` 与软链）。"""
    return os.path.realpath(os.fsdecode(os.fspath(path)))


def _is_within(root_real: str, candidate: str) -> bool:
    """判断 candidate 是否等于 root_real 或位于其内部。"""
    try:
        return os.path.commonpath([root_real, candidate]) == root_real
    except ValueError:
        # 不同驱动器（Windows）或非法组合无法比较公共前缀，按越界处理。
        return False


def _resolve_candidate(raw: str, root_real: str) -> Optional[str]:
    """解析单个候选路径；越出 root_real 或含非法字符时返回 None。"""
    if not raw or "\x00" in raw:
        return None
    if os.path.isabs(raw):
        candidate = normalize(raw)
    else:
        candidate = normalize(os.path.join(root_real, raw))
    if not _is_within(root_real, candidate):
        return None
    return candidate


def resolve_against_root(path: PathLike, root: PathLike) -> Optional[str]:
    """把不可信路径安全地解析到 ``root`` 内。

    返回规范化后的绝对路径；若路径为空、含 NUL、是越界的绝对路径、通过
    ``../`` 逃出、经软链指向 ``root`` 外，或 URL 解码后的任意形式会逃出
    ``root``，则返回 ``None``。
    """
    raw = os.fsdecode(os.fspath(path))
    root_real = normalize(root)

    candidate = _resolve_candidate(raw, root_real)
    if candidate is None:
        return None

    # 逐层 URL 解码探测：任一层解析到 root 之外都拒绝；原始 candidate 才是返回值。
    probe = raw
    for _ in range(_MAX_URL_DECODE_ROUNDS):
        decoded = urllib.parse.unquote(probe)
        if decoded == probe:
            break
        if _resolve_candidate(decoded, root_real) is None:
            return None
        probe = decoded

    return candidate


def safe_read(path: PathLike, root: PathLike) -> Optional[str]:
    """安全读取 ``root`` 内的文本文件。

    路径被 ``resolve_against_root`` 拒绝（返回 ``None``）时返回 ``None``，
    不会打开任何文件；路径合法但文件不存在、不可读或是目录时，按常规
    ``open`` 行为抛出 ``OSError``。
    """
    target = resolve_against_root(path, root)
    if target is None:
        return None
    with open(target, "r", encoding="utf-8", errors="replace") as handle:
        return handle.read()
