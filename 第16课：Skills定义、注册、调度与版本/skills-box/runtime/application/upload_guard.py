"""文件上传防护。

实现流程（三重校验，层层递进）：

    validate_upload(filename, content)
      ├─ sanitize_filename()   去除路径/目录/危险字符，防止目录穿越
      ├─ ext_allowlist()       扩展名白名单（只允许 .jpg/.png/.txt 等）
      ├─ sniff_mime(content)   魔数嗅探，判断文件真实类型
      └─ 扩展名 ↔ 魔数一致才放行（防「图片马」/ 伪装扩展名）
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass

# 允许的扩展名 → 对应魔数签名
_ALLOWED = {
    "jpg": b"\xff\xd8\xff",
    "png": b"\x89PNG\r\n\x1a\n",
    "gif": (b"GIF87a", b"GIF89a"),
    "pdf": b"%PDF",
    "txt": None,  # 纯文本无固定魔数，仅做扩展名白名单
}


@dataclass
class UploadDecision:
    allowed: bool
    reason: str = ""
    safe_name: str = ""


def sanitize_filename(filename: str) -> str:
    """净化文件名：去掉路径、目录、危险字符，只保留安全字符。"""
    base = os.path.basename(filename.replace("\\", "/"))  # 去路径/目录
    base = re.sub(r"[^A-Za-z0-9._-]", "_", base)          # 去危险字符
    return base or "upload"


def sniff_mime(content: bytes, ext: str) -> bool:
    """魔数嗅探：判断文件真实类型是否与扩展名一致。"""
    sig = _ALLOWED.get(ext.lower())
    if sig is None:
        return True  # 无魔数的类型（txt）只做扩展名白名单
    sigs = sig if isinstance(sig, tuple) else (sig,)
    return any(content.startswith(s) for s in sigs)


def validate_upload(filename: str, content: bytes) -> UploadDecision:
    """上传校验入口。"""
    safe_name = sanitize_filename(filename)
    ext = safe_name.rsplit(".", 1)[-1].lower() if "." in safe_name else ""

    if ext not in _ALLOWED:
        return UploadDecision(False, f"扩展名 {ext!r} 不在白名单", safe_name)

    if not sniff_mime(content, ext):
        return UploadDecision(False, f"文件内容与扩展名 {ext!r} 不符（疑似伪装）", safe_name)

    return UploadDecision(True, safe_name=safe_name)
