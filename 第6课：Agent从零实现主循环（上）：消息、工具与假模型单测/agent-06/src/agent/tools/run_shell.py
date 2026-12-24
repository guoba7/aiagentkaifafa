from __future__ import annotations

import subprocess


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

    def __init__(self, timeout: float = 20.0):
        self._timeout = timeout

    def run(self, command: str) -> str:
        # shell=True 是 agent 的核心能力，但存在命令注入风险：务必在沙箱/容器中运行本工具。
        proc = subprocess.run(
            command, shell=True, capture_output=True, text=True, timeout=self._timeout
        )
        out = (proc.stdout or "") + (proc.stderr or "")
        return out.strip() or f"(退出码 {proc.returncode})"
