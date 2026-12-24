"""子 agent 注册表：内存 + 磁盘持久化 + 线程锁。"""
from __future__ import annotations

import json
import threading
from pathlib import Path

from .base_agent import AgentSpec


class AgentRegistry:
    def __init__(self, path: str | None = None):
        self._lock = threading.RLock()
        self._path = path
        self._specs: dict[str, AgentSpec] = {}
        if path and Path(path).exists():
            self._load()

    def register(self, spec: AgentSpec) -> None:
        with self._lock:
            self._specs[spec.name] = spec
            self._save()

    def get(self, name: str) -> AgentSpec | None:
        with self._lock:
            return self._specs.get(name)

    def list(self) -> list[str]:
        with self._lock:
            return sorted(self._specs)

    def _load(self) -> None:
        data = json.loads(Path(self._path).read_text(encoding="utf-8"))
        for item in data:
            spec = AgentSpec(**item)
            self._specs[spec.name] = spec

    def _save(self) -> None:
        if not self._path:
            return
        data = [s.model_dump() for s in self._specs.values()]
        Path(self._path).write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
