from __future__ import annotations

import os
import signal
import subprocess
import time

from ..cancel import CancelledError, CancellationToken


def _kill_process_group(proc: subprocess.Popen) -> None:
    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


class RunShellTool:
    name = "run_shell"
    description = "执行一条 shell 命令并返回 stdout/stderr。仅在可信沙箱环境运行。"
    parameters = {
        "type": "object",
        "properties": {
            "command": {"type": "string", "description": "要执行的 shell 命令"},
        },
        "required": ["command"],
    }

    # 自管理生命周期：执行器把 timeout/cancel 传进来，本工具负责真正 kill 子进程
    accepts_timeout = True
    accepts_cancel = True

    def __init__(self, timeout: float = 20.0, poll_interval: float = 0.1):
        self._timeout = timeout
        self._poll_interval = poll_interval

    def run(
        self,
        command: str,
        timeout: float | None = None,
        cancel: CancellationToken | None = None,
    ) -> str:
        effective = self._timeout if timeout is None else timeout
        # shell=True 是 agent 的核心能力，但存在命令注入风险：务必在沙箱/容器中运行。
        proc = subprocess.Popen(
            command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, start_new_session=True,
        )
        deadline = time.monotonic() + effective
        while True:
            if cancel is not None and cancel.is_cancelled:
                _kill_process_group(proc)
                raise CancelledError(cancel.hard, "run_shell subprocess killed")
            if time.monotonic() >= deadline:
                _kill_process_group(proc)
                return f"(命令超时 {effective}s，已终止子进程)"
            try:
                out, err = proc.communicate(timeout=self._poll_interval)
                break
            except subprocess.TimeoutExpired:
                continue

        result = (out or "") + (err or "")
        return result.strip() or f"(退出码 {proc.returncode})"
