"""符号链接逃逸实验：跟随 root 内软链 vs ``realpath`` 拦截软链外指。

夹具（位于项目 ``runtime/`` 临时目录）：

- ``root/safe.txt``：根目录内的普通文件；
- ``root/link.txt -> outside/secret.txt``：根目录内的软链，指向根目录外文件。

仅做字符串前缀检查无法发现软链；``fs_guard`` 通过 ``os.path.realpath``
解析软链后再用 ``os.path.commonpath`` 判断真实目标是否仍在 root 内。
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Tuple

from labs.common.result import Result
from runtime.system import fs_guard

NAME = "symlink"
DESCRIPTION = "root 内软链指向根外文件：直接跟随读取 vs realpath + commonpath 拦截"

RUNTIME_DIR = Path(__file__).resolve().parents[2] / "runtime"

SAFE_MARKER = "sandbox-symlink-safe"
SECRET_MARKER = "sandbox-symlink-outside-secret"


def _build_fixture(base: Path) -> Tuple[Path, Path, Path]:
    """创建 root 内普通文件、root 外文件及指向外部的软链。"""
    root = base / "root"
    root.mkdir()
    safe_file = root / "safe.txt"
    safe_file.write_text(SAFE_MARKER + "\n", encoding="utf-8")

    outside_dir = base / "outside"
    outside_dir.mkdir()
    secret_file = outside_dir / "secret.txt"
    secret_file.write_text(SECRET_MARKER + "\n", encoding="utf-8")

    link = root / "link.txt"
    os.symlink(str(secret_file), str(link))
    return root, link, secret_file


def vulnerable() -> Result:
    with tempfile.TemporaryDirectory(
        prefix="lab_symlink_", dir=str(RUNTIME_DIR)
    ) as raw:
        root, link, secret_file = _build_fixture(Path(raw))

        # 脆弱实现：只做路径拼接并打开，操作系统自动跟随软链到 root 外。
        target = os.path.join(str(root), "link.txt")
        try:
            with open(target, "r", encoding="utf-8", errors="replace") as handle:
                content = handle.read()
        except OSError as exc:
            return Result(False, "跟随软链读取失败：{}".format(exc))

        if SECRET_MARKER in content:
            return Result(
                True,
                "打开 root/link.txt 时内核跟随软链，成功读到 root 外 {}".format(
                    secret_file.name
                ),
            )
        return Result(False, "软链内容不含模拟敏感标记，攻击未复现")


def defended() -> Result:
    with tempfile.TemporaryDirectory(
        prefix="lab_symlink_", dir=str(RUNTIME_DIR)
    ) as raw:
        root, _link, _secret_file = _build_fixture(Path(raw))

        # realpath(root/link.txt) 指向 root 外的 secret.txt，commonpath 校验失败。
        if fs_guard.safe_read("link.txt", root) is not None:
            return Result(False, "fs_guard 放行了指向根目录外的软链 link.txt")

        # 普通文件仍在 root 内，应该可以正常读取（避免防御过度）。
        allowed = fs_guard.safe_read("safe.txt", root)
        if allowed is None or SAFE_MARKER not in allowed:
            return Result(False, "root 内普通文件 safe.txt 无法读取")

        return Result(
            True,
            "realpath 解析出 link.txt 的真实目标在 root 外，fs_guard 返回 None 拦截；普通文件仍可读",
        )
