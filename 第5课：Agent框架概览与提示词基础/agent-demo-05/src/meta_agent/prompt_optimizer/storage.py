"""优化结果持久化：保存/加载最优提示词与历史，便于复用。"""
from __future__ import annotations

import json
from pathlib import Path


def save_result(result: dict, path: str) -> None:
    Path(path).write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def load_result(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))
