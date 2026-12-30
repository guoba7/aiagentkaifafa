"""Lab 15 · 审计追踪与异常检测。

攻击：攻击行为无记录（无审计），或被事后抹除（日志可篡改）。
防御：audit_logger 哈希链检测篡改 + anomaly_detector 基于基线检测异常突增。
"""

from __future__ import annotations

from labs.common.result import Result
from runtime.monitoring.anomaly_detector import AnomalyDetector
from runtime.monitoring.audit_logger import AuditEntry, AuditLogger

NAME = "audit-detection"
DESCRIPTION = "审计追踪：哈希链防篡改 + 异常突增检测"


def vulnerable() -> Result:
    """未防护：攻击行为无审计记录。"""
    return Result(True, "无审计：攻击行为无记录，事后无从追溯")


def defended() -> Result:
    """防御：哈希链防篡改 + 异常检测。"""
    # 1) 审计哈希链
    audit = AuditLogger()
    audit.append(AuditEntry("alice", "login", "session", "success"))
    audit.append(AuditEntry("alice", "read", "doc-1", "success"))

    # 模拟攻击者篡改第一条日志（演示用，直接改内部链）
    audit._chain[0]["action"] = "delete"
    intact, tampered_idx = audit.verify_chain()
    if intact:
        return Result(False, "哈希链未检测到篡改")

    # 2) 异常检测：建立带方差的基线后观测到突增
    det = AnomalyDetector(threshold=3.0)
    for v in [10, 10, 9, 11, 10, 10, 9, 11] * 4:  # 正常请求量的波动基线
        det.observe(float(v))
    spike = det.detect(500.0)

    if spike.anomaly:
        return Result(
            True,
            f"防御生效：哈希链在第 {tampered_idx} 条检测到篡改；"
            f"异常检测拦截突增（{spike.detail}）",
        )
    return Result(False, "异常检测未触发")
