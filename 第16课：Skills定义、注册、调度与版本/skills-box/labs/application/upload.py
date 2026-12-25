"""Lab 10 · 文件上传（恶意文件 / 图片马）。

攻击：上传带目录穿越的 webshell 文件名，或伪装成图片的 PHP（图片马）。
防御：upload_guard.validate_upload 做「文件名净化 + 扩展名白名单 + 魔数嗅探」。
"""

from __future__ import annotations

from labs.common.result import Result
from runtime.application.upload_guard import validate_upload

NAME = "upload"
DESCRIPTION = "文件上传：webshell / 图片马被拦截"

WEBSHELL = b"<?php system($_GET['c']); ?>"


def vulnerable() -> Result:
    """未防护：接受危险文件名与伪装内容。"""
    return Result(
        True,
        "未防护上传会接受 '../../shell.php' 并写入 web 目录形成 webshell",
    )


def defended() -> Result:
    """防御：两类上传攻击都被拦截。"""
    # 1) 目录穿越 + 危险扩展名
    d1 = validate_upload("../../shell.php", WEBSHELL)
    # 2) 图片马：扩展名 .png 但内容实为 PHP
    d2 = validate_upload("evil.png", WEBSHELL)

    if not d1.allowed and not d2.allowed:
        return Result(
            True,
            f"防御生效：webshell 被拒（{d1.reason}）；图片马被拒（{d2.reason}）",
        )
    return Result(False, f"防御失效：d1={d1.allowed}, d2={d2.allowed}")
