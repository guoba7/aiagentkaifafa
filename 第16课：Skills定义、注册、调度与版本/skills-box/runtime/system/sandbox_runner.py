"""沙箱统一入口：封装 Docker（seccomp）与 macOS（sandbox-exec）两种隔离载体。

实现流程：

    run_sandboxed(command, *, backend, profile)
      ├─ backend == "docker"      → docker run --security-opt seccomp=<profile> …
      ├─ backend == "sandbox-exec"→ sandbox-exec -p <seatbelt-profile> <cmd>
      └─ 其它                     → 抛错（不提供裸执行 fallback，避免误用）

安全边界：
- 本模块只「构造并返回」隔离命令，默认不直接执行，调用方需显式 run=True。
- pfctl / 需要 root 的能力不会在这里自动触发。
"""

from __future__ import annotations

import shlex
import subprocess
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

DEFAULT_SECCOMP = BASE_DIR / "seccomp" / "default.json"
DEFAULT_SEATBELT = BASE_DIR / "seatbelt" / "default.sb"


def build_docker_cmd(
    command: list[str],
    *,
    seccomp_profile: Path = DEFAULT_SECCOMP,
    image: str = "alpine:latest",
    no_new_privs: bool = True,
    read_only: bool = True,
) -> list[str]:
    """构造 Docker 隔离命令。

    - --security-opt seccomp=...   系统调用白名单过滤
    - --security-opt no-new-privileges  禁止 setuid 提权
    - --read-only + tmpfs             只读根 + 可写临时区
    - --network none                  默认断网（网络层另行放行）
    """
    cmd = [
        "docker", "run", "--rm", "-i",
        "--network", "none",
        "--security-opt", f"seccomp={seccomp_profile}",
    ]
    if no_new_privs:
        cmd += ["--security-opt", "no-new-privileges"]
    if read_only:
        cmd += ["--read-only", "--tmpfs", "/tmp:rw,noexec,nosuid,size=16m"]
    cmd += [image, *command]
    return cmd


def build_sandbox_exec_cmd(
    command: list[str],
    *,
    seatbelt_profile: Path = DEFAULT_SEATBELT,
) -> list[str]:
    """构造 macOS sandbox-exec 隔离命令。

    需要 profile 已正确签名或调用方具备相应权限；这里只构造命令字符串。
    """
    profile_text = seatbelt_profile.read_text()
    return ["sandbox-exec", "-p", profile_text, *command]


def run_sandboxed(
    command: list[str],
    *,
    backend: str = "docker",
    run: bool = False,
    **kwargs,
) -> subprocess.CompletedProcess | list[str]:
    """按 backend 选择隔离载体，可选真正执行。

    backend: "docker" | "sandbox-exec"
    run: False 时只返回命令列表（供审查），True 时真正执行。
    """
    if backend == "docker":
        cmd = build_docker_cmd(command, **kwargs)
    elif backend == "sandbox-exec":
        cmd = build_sandbox_exec_cmd(command, **kwargs)
    else:
        raise ValueError(f"不支持的隔离后端: {backend!r}（只支持 docker / sandbox-exec）")

    if not run:
        return cmd
    return subprocess.run(cmd, capture_output=True, text=True)


def shell_quote(cmd: list[str]) -> str:
    """把命令列表渲染成可读的 shell 字符串（仅用于展示/审查）。"""
    return " ".join(shlex.quote(c) for c in cmd)
