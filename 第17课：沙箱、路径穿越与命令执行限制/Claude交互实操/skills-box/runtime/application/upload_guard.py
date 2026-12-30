"""应用层文件上传守卫：文件名净化、扩展名白名单与魔数校验。

原理
----
上传文件名与内容都来自不可信输入，至少需要三层校验：

1. **文件名净化**：去掉目录部分（``../``、``\\``、绝对路径）与危险字符，只保留
   ``[A-Za-z0-9._-]``，消除路径穿越与特殊字符注入；
2. **扩展名白名单**：仅允许 ``.jpg`` / ``.png`` / ``.gif`` / ``.pdf`` / ``.txt``；
   扩展名来自净化后的文件名并转小写后精确匹配；
3. **内容魔数（magic bytes）校验**：按扩展名比对文件头签名，防止把脚本或
   可执行文件改名为图片/文档绕过扩展名检查；``.txt`` 没有固定魔数，只靠扩展名
   白名单放行。

本模块不落盘、不执行任何文件；它只做判定，返回安全文件名供调用方在受控目录
中使用。魔数校验是基础防线，生产环境还应配合隔离存储、随机重命名、大小限制
与病毒扫描。

实现流程
--------
1. ``sanitize_filename`` 取最后一个路径片段，替换非法字符为 ``_``，折叠连续
   点号并去掉前导点，拒绝空名/``.``/``..``；
2. ``sniff_mime`` 按扩展名查 ``_ALLOWED``：``.txt`` 直接通过；其余扩展名检查
   ``content`` 是否以对应魔数开头（GIF 支持 ``GIF87a`` 与 ``GIF89a``）；
3. ``validate_upload`` 依次完成文件名净化、扩展名白名单与魔数校验，返回
   ``UploadDecision(allowed, reason, safe_name)``。
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Dict, Optional, Tuple, Union

__all__ = [
    "UploadDecision",
    "sanitize_filename",
    "sniff_mime",
    "validate_upload",
]

# 扩展名到魔数映射：None 表示该类型没有固定魔数，仅依靠白名单与文件名净化。
_ALLOWED: Dict[str, Optional[Union[bytes, Tuple[bytes, ...]]]] = {
    ".jpg": b"\xff\xd8\xff",
    ".png": b"\x89PNG\r\n\x1a\n",
    ".gif": (b"GIF87a", b"GIF89a"),
    ".pdf": b"%PDF",
    ".txt": None,
}

_ILLEGAL_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]")
_MULTI_DOT_RE = re.compile(r"\.{2,}")


@dataclass
class UploadDecision:
    """上传判定：allowed=True 时 safe_name 为净化后的安全文件名。"""

    allowed: bool
    reason: str = ""
    safe_name: str = ""


def sanitize_filename(filename: str) -> str:
    """去掉目录与危险字符，净化为只含 ``[A-Za-z0-9._-]`` 的安全文件名。

    去除最后一个 ``/`` 或 ``\\`` 之前的全部目录部分；把非法字符替换为 ``_``；
    折叠连续点号并去掉前导点，避免 ``..``、隐藏文件与空扩展名绕过；结果为空
    或仅为 ``.`` / ``..`` 时返回空串（默认拒绝）。
    """
    if not isinstance(filename, str) or not filename:
        return ""

    basename = filename.replace("\\", "/").rsplit("/", 1)[-1]
    cleaned = _ILLEGAL_FILENAME_RE.sub("_", basename)
    cleaned = _MULTI_DOT_RE.sub(".", cleaned)
    cleaned = cleaned.lstrip(".")
    if not cleaned or cleaned in (".", ".."):
        return ""
    return cleaned


def _to_bytes(content: object) -> Optional[bytes]:
    if isinstance(content, (bytes, bytearray, memoryview)):
        return bytes(content)
    if isinstance(content, str):
        return content.encode("utf-8")
    return None


def sniff_mime(content: object, ext: str) -> bool:
    """按扩展名校验内容魔数；``.txt`` 无魔数仅白名单放行，其它按字节前缀比对。"""
    if not isinstance(ext, str) or not ext:
        return False
    normalized_ext = ext.lower()
    if not normalized_ext.startswith("."):
        normalized_ext = "." + normalized_ext
    if normalized_ext not in _ALLOWED:
        return False

    raw = _to_bytes(content)
    if raw is None:
        return False

    expected = _ALLOWED[normalized_ext]
    if expected is None:
        return True
    if isinstance(expected, bytes):
        signatures = (expected,)
    else:
        signatures = tuple(expected)
    return any(raw.startswith(signature) for signature in signatures)


def validate_upload(filename: str, content: object) -> UploadDecision:
    """校验上传：文件名净化 → 扩展名白名单 → 内容魔数，全部通过才允许。"""
    safe_name = sanitize_filename(filename)
    if not safe_name:
        return UploadDecision(False, "非法或空文件名", "")

    extension = os.path.splitext(safe_name)[1].lower()
    if extension not in _ALLOWED:
        return UploadDecision(
            False,
            "不允许的文件扩展名：{!r}".format(extension or "(无)"),
            safe_name,
        )

    if not sniff_mime(content, extension):
        return UploadDecision(
            False,
            "文件内容与扩展名不匹配（魔数校验失败）",
            safe_name,
        )

    return UploadDecision(True, "", safe_name)
