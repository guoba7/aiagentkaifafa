from __future__ import annotations

from pathlib import Path


class ReadFileTool:
    name = "read_file"
    description = "读取指定文件的内容（UTF-8 文本）。"
    parameters = {
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "要读取的文件路径"},
        },
        "required": ["path"],
    }

    def run(self, path: str) -> str:
        p = Path(path).expanduser()
        return p.read_text(encoding="utf-8")
