"""文件上传实验：按原始文件名写入 vs 扩展名白名单 + 规范化目标路径。

夹具位于项目 ``runtime/`` 下的临时目录，写入的内容只是无意义的文本探针，
不会执行上传文件：

- 脆弱实现直接 ``join(uploads, filename)``：``../escape.txt`` 被写到 uploads
  之外；``shell.php`` 不受扩展名限制直接落盘；
- 加固实现先检查扩展名白名单，再用 ``fs_guard.resolve_against_root`` 规范化
  目标路径并限制在 uploads 内，越界路径与非白名单扩展名均被拒绝，合法
  ``note.txt`` 仍可安全保存。
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Optional

from labs.common.result import Result
from runtime.system import fs_guard

NAME = "upload"
DESCRIPTION = "按原始文件名写入（../ 越界、任意扩展名）vs 扩展名白名单与规范化路径限制"

RUNTIME_DIR = Path(__file__).resolve().parents[2] / "runtime"

ALLOWED_EXTENSIONS = frozenset({".txt", ".png", ".jpg", ".jpeg", ".pdf"})
TRAVERSAL_FILENAME = "../escape.txt"
DISALLOWED_FILENAME = "shell.php"
SAFE_FILENAME = "note.txt"

UPLOAD_CONTENT = "sandbox-upload-probe"
SAFE_CONTENT = "sandbox-safe-upload"


def vulnerable() -> Result:
    with tempfile.TemporaryDirectory(
        prefix="lab_upload_", dir=str(RUNTIME_DIR)
    ) as raw:
        base = Path(raw)
        uploads = base / "uploads"
        uploads.mkdir()

        # 1) 原始文件名直接拼接：../ 让文件逃出 uploads 根目录。
        escape_target = base / "escape.txt"
        naive_target = os.path.join(str(uploads), TRAVERSAL_FILENAME)
        with open(naive_target, "w", encoding="utf-8") as handle:
            handle.write(UPLOAD_CONTENT)
        escaped = (
            escape_target.is_file()
            and escape_target.read_text(encoding="utf-8") == UPLOAD_CONTENT
        )

        # 2) 不校验扩展名：.php 直接写入 uploads。
        php_target = os.path.join(str(uploads), DISALLOWED_FILENAME)
        with open(php_target, "w", encoding="utf-8") as handle:
            handle.write(UPLOAD_CONTENT)
        php_written = os.path.isfile(php_target)

        if escaped and php_written:
            return Result(
                True,
                "原始文件名 ../escape.txt 写出 uploads 根目录之外；shell.php 绕过扩展名限制落盘",
            )
        return Result(
            False,
            "上传攻击未完全复现（越界写入={}，任意扩展名写入={}）".format(
                escaped, php_written
            ),
        )


def _safe_store(
    uploads_root: Path, filename: str, content: str
) -> Optional[str]:
    """加固后的上传落盘：扩展名白名单 + 规范化路径必须留在 uploads_root 内。"""
    extension = os.path.splitext(filename)[1].lower()
    if extension not in ALLOWED_EXTENSIONS:
        return None

    target = fs_guard.resolve_against_root(filename, uploads_root)
    if target is None:
        return None

    with open(target, "w", encoding="utf-8") as handle:
        handle.write(content)
    return target


def defended() -> Result:
    with tempfile.TemporaryDirectory(
        prefix="lab_upload_", dir=str(RUNTIME_DIR)
    ) as raw:
        base = Path(raw)
        uploads = base / "uploads"
        uploads.mkdir()

        # 越界路径与非法扩展名都应被拒绝，且不能留下任何文件。
        for filename in (TRAVERSAL_FILENAME, DISALLOWED_FILENAME):
            if _safe_store(uploads, filename, UPLOAD_CONTENT) is not None:
                return Result(
                    False, "不安全上传未被拦截：{!r}".format(filename)
                )

        escape_target = base / "escape.txt"
        php_target = uploads / DISALLOWED_FILENAME
        if escape_target.exists() or php_target.exists():
            return Result(False, "被拒绝的上传仍在磁盘上留下了文件")

        # 合法文件应被规范化到 uploads 根目录内并成功写入。
        safe_target = _safe_store(uploads, SAFE_FILENAME, SAFE_CONTENT)
        if safe_target is None:
            return Result(False, "合法文件 {} 被错误拒绝".format(SAFE_FILENAME))

        uploads_real = fs_guard.normalize(uploads)
        safe_real = fs_guard.normalize(safe_target)
        if os.path.commonpath([uploads_real, safe_real]) != uploads_real:
            return Result(False, "合法文件规范化后的路径仍不在 uploads 内")

        if not (uploads / SAFE_FILENAME).is_file():
            return Result(False, "合法文件未按预期写入 uploads/note.txt")

        return Result(
            True,
            "拒绝越界文件名 ../escape.txt 与非白名单扩展名 shell.php；note.txt 规范化后安全写入 uploads 根目录",
        )
