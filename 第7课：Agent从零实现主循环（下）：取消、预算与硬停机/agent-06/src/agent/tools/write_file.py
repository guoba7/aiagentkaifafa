from __future__ import annotations

from pathlib import Path

from ..types import ToolOutcome


class WriteFileTool:
    """可逆写文件工具：记录原内容，undo 可恢复。用于演示「工具副作用撤销」。"""

    name = "write_file"
    description = "写入文件内容（可撤销：记录原内容，undo 可恢复）"
    parameters = {
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "文件路径"},
            "content": {"type": "string", "description": "要写入的文本内容"},
        },
        "required": ["path", "content"],
    }

    def run(self, path: str, content: str) -> ToolOutcome:
        p = Path(path).expanduser()
        original = p.read_text(encoding="utf-8") if p.exists() else None
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")

        def undo() -> None:
            if original is None:
                p.unlink(missing_ok=True)
            else:
                p.write_text(original, encoding="utf-8")

        return ToolOutcome(output=f"已写入 {path}", undo=undo)
