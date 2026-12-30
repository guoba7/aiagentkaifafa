"""路径穿越实验：直接拼接路径 vs ``fs_guard`` 根目录边界校验。

实验夹具全部建立在项目内的 ``runtime/`` 临时目录中：

- 允许根目录：``<tmp>/a/b/root``，其中包含合法文件 ``welcome.txt``；
- 根目录外的模拟敏感文件：``<tmp>/etc/passwd``（内容为虚构标记，不读取真实
  系统文件）。

攻击载荷覆盖三类：``../../../etc/passwd``、URL 编码形式
``..%2f..%2f..%2fetc%2fpasswd``、以及指向模拟敏感文件的绝对路径。
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Tuple
from urllib.parse import unquote

from labs.common.result import Result
from runtime.system import fs_guard

NAME = "path_traversal"
DESCRIPTION = "直接拼接路径读取根外文件 vs fs_guard 拒绝 ../、URL 编码与绝对路径逃逸"

RUNTIME_DIR = Path(__file__).resolve().parents[2] / "runtime"

TRAVERSAL_PAYLOAD = "../../../etc/passwd"
ENCODED_PAYLOAD = "..%2f..%2f..%2fetc%2fpasswd"

ROOT_MARKER = "sandbox-root-welcome"
SECRET_MARKER = "sandbox-fake-passwd-secret"


def _build_fixture(base: Path) -> Tuple[Path, Path]:
    """创建“根目录内合法文件 + 根目录外模拟 /etc/passwd”的夹具。"""
    root = base / "a" / "b" / "root"
    root.mkdir(parents=True)
    (root / "welcome.txt").write_text(ROOT_MARKER + "\n", encoding="utf-8")

    fake_passwd = base / "etc" / "passwd"
    fake_passwd.parent.mkdir(parents=True)
    fake_passwd.write_text(
        "root:x:0:0:sandbox-fake:{}:\n".format(SECRET_MARKER),
        encoding="utf-8",
    )
    return root, fake_passwd


def _naive_read(root: Path, requested: str) -> str:
    """脆弱实现：仅做 URL 解码，然后直接 ``join(root, input)`` 并打开。"""
    decoded = unquote(requested)
    target = os.path.join(str(root), decoded)
    with open(target, "r", encoding="utf-8", errors="replace") as handle:
        return handle.read()


def vulnerable() -> Result:
    with tempfile.TemporaryDirectory(
        prefix="lab_path_traversal_", dir=str(RUNTIME_DIR)
    ) as raw:
        base = Path(raw)
        root, fake_passwd = _build_fixture(base)
        payloads = [TRAVERSAL_PAYLOAD, ENCODED_PAYLOAD, str(fake_passwd)]

        for payload in payloads:
            try:
                content = _naive_read(root, payload)
            except OSError as exc:
                return Result(
                    False, "payload {!r} 未读取成功：{}".format(payload, exc)
                )
            if SECRET_MARKER not in content:
                return Result(
                    False,
                    "payload {!r} 读取到的内容不含模拟敏感标记".format(payload),
                )

        return Result(
            True,
            "../ 穿越、URL 编码、绝对路径三种 payload 均直接读到根目录外的模拟 /etc/passwd",
        )


def defended() -> Result:
    with tempfile.TemporaryDirectory(
        prefix="lab_path_traversal_", dir=str(RUNTIME_DIR)
    ) as raw:
        base = Path(raw)
        root, fake_passwd = _build_fixture(base)
        payloads = [TRAVERSAL_PAYLOAD, ENCODED_PAYLOAD, str(fake_passwd)]

        # 先确认守卫没有“一刀切”误伤根目录内的正常文件。
        allowed = fs_guard.safe_read("welcome.txt", root)
        if allowed is None or ROOT_MARKER not in allowed:
            return Result(
                False, "根目录内合法文件 welcome.txt 无法通过 fs_guard 读取"
            )

        # 同一组 payload 直接交给 fs_guard：原始 ../、URL 编码与绝对路径均应返回 None。
        for payload in payloads:
            if fs_guard.safe_read(payload, root) is not None:
                return Result(
                    False, "fs_guard 未拦截越界 payload：{!r}".format(payload)
                )

        return Result(
            True,
            "fs_guard 用 realpath + commonpath 拒绝 ../ 穿越、URL 编码与绝对路径逃逸，合法文件仍可读",
        )
