"""审计日志（防篡改哈希链）。

实现流程：

    append(entry)
      ├─ 构造记录 record = (timestamp, actor, action, resource, result)
      ├─ 计算 hash_n = sha256(serialize(record) || hash_{n-1})
      └─ 追加写入（hash 依赖上一条，形成哈希链）

    verify_chain()
      └─ 从头重算每条 hash，任一不匹配 → 判定被篡改

原理：哈希链让「篡改任意一条」都会导致其后所有 hash 失效，可被检测。
"""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, field


@dataclass
class AuditEntry:
    actor: str
    action: str
    resource: str
    result: str
    timestamp: float = field(default_factory=time.time)


class AuditLogger:
    """防篡改审计日志。"""

    def __init__(self) -> None:
        self._chain: list[dict] = []
        self._prev_hash = ""  # 链首的「前驱哈希」为空

    def append(self, entry: AuditEntry) -> dict:
        """追加一条审计记录，返回带哈希的完整记录。"""
        body = {
            "timestamp": entry.timestamp,
            "actor": entry.actor,
            "action": entry.action,
            "resource": entry.resource,
            "result": entry.result,
        }
        serialized = json.dumps(body, sort_keys=True)
        # 当前记录的哈希 = H(记录内容 || 上一条哈希)
        entry_hash = hashlib.sha256(
            (serialized + self._prev_hash).encode()
        ).hexdigest()

        record = {**body, "hash": entry_hash, "prev_hash": self._prev_hash}
        self._chain.append(record)
        self._prev_hash = entry_hash
        return record

    def verify_chain(self) -> tuple[bool, int | None]:
        """校验整条链的完整性。返回 (是否完整, 首个被篡改的索引)。"""
        prev = ""
        for i, rec in enumerate(self._chain):
            body = {k: rec[k] for k in
                    ("timestamp", "actor", "action", "resource", "result")}
            serialized = json.dumps(body, sort_keys=True)
            expected = hashlib.sha256((serialized + prev).encode()).hexdigest()
            if rec["hash"] != expected or rec["prev_hash"] != prev:
                return False, i
            prev = rec["hash"]
        return True, None

    def entries(self) -> list[dict]:
        return list(self._chain)
