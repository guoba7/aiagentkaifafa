"""审计与异常检测实验：攻击无记录无告警 vs 审计 + 滑动窗口高频失败告警。

模拟攻击者 ``mallory`` 在 60 秒窗口内连续发起 5 次未授权管理操作
（``admin:delete_users``），全部被业务拒绝：

- ``vulnerable``：业务拒绝请求后不写审计日志，也没有异常检测，安全事件完全
  不可见、不可追溯；
- ``defended``：每次拒绝都通过 ``AuditLogger`` 记录结构化事件（时间、主体、
  动作、结果），并交给 ``AnomalyDetector`` 做滑动窗口统计；同一主体失败达到
  3 次时触发高频异常告警，告警本身也写入审计日志，可用 ``by_subject`` 检索。

本实验全部使用固定合成时间戳与虚构主体，不访问网络、不写真实日志文件。
"""

from __future__ import annotations

from typing import Any, Dict, List

from labs.common.result import Result
from runtime.monitoring import anomaly_detector, audit_logger

NAME = "audit_detection"
DESCRIPTION = "未授权攻击无审计记录与告警 vs audit_logger 记录 + anomaly_detector 滑动窗口高频失败告警"

ATTACKER = "mallory"
ATTACK_ACTION = "admin:delete_users"
ATTEMPTS = 5
BASE_TIME = 1_700_000_000.0  # 固定合成时间戳，保证结果可重复
WINDOW_SECONDS = 60.0
ALERT_THRESHOLD = 3


def vulnerable() -> Result:
    # 脆弱实现：请求被拒绝，但没有审计记录，也没有任何告警。
    audit_events: List[Dict[str, Any]] = []
    alerted = False
    denied_attempts = ATTEMPTS

    if denied_attempts == ATTEMPTS and not audit_events and not alerted:
        return Result(
            True,
            "{} 次未授权管理操作被拒绝，但未写入任何审计事件、也没有高频失败告警，攻击不可见且不可追溯".format(
                ATTEMPTS
            ),
        )
    return Result(False, "脆弱场景未按预期缺少审计记录，攻击未复现")


def defended() -> Result:
    logger = audit_logger.AuditLogger()
    detector = anomaly_detector.AnomalyDetector(
        window_seconds=WINDOW_SECONDS,
        threshold=ALERT_THRESHOLD,
    )

    alerted = False
    alert_time = BASE_TIME
    last_time = BASE_TIME

    for index in range(ATTEMPTS):
        attempt_time = BASE_TIME + index
        last_time = attempt_time

        # 服务端拒绝未授权动作，并记录结构化审计事件（时间/主体/动作/结果）。
        event = logger.record(
            ATTACKER,
            ATTACK_ACTION,
            "denied",
            detail="权限不足，拒绝执行管理操作",
            timestamp=attempt_time,
        )
        # 异常检测器消费审计事件，统计该主体在滑动窗口内的失败次数。
        triggered = detector.observe(event, now=attempt_time)
        if triggered and not alerted:
            alerted = True
            alert_time = attempt_time
            logger.record(
                "monitor",
                "anomaly_alert",
                "alert",
                detail="{} 在 {} 秒窗口内失败达到 {} 次".format(
                    ATTACKER, int(WINDOW_SECONDS), ALERT_THRESHOLD
                ),
                timestamp=attempt_time,
            )

    attacker_events = logger.by_subject(ATTACKER)
    required_fields = {"timestamp", "subject", "action", "result"}
    if len(attacker_events) != ATTEMPTS:
        return Result(
            False,
            "按主体检索到 {} 条事件，预期 {} 条".format(
                len(attacker_events), ATTEMPTS
            ),
        )
    if not all(required_fields <= set(event) for event in attacker_events):
        return Result(False, "审计事件缺少时间/主体/动作/结果字段")
    if not all(event["result"] == "denied" for event in attacker_events):
        return Result(False, "审计事件结果记录不符合预期")

    if not alerted:
        return Result(False, "达到高频失败阈值但异常检测器没有告警")
    if detector.failure_count(ATTACKER, now=last_time) < ALERT_THRESHOLD:
        return Result(False, "窗口内失败次数统计低于告警阈值")
    if not detector.is_anomalous(ATTACKER, now=last_time):
        return Result(False, "AnomalyDetector 未判定为高频异常")

    alert_events = logger.by_subject("monitor")
    if not any(
        event["action"] == "anomaly_alert" and event["result"] == "alert"
        for event in alert_events
    ):
        return Result(False, "高频失败告警未写入审计日志")

    return Result(
        True,
        "audit_logger 记录 {} 条 {} 的 denied 事件并可按主体检索；anomaly_detector 在 {} 秒窗口内第 {} 次失败（t=+{}s）触发高频告警并写入审计日志".format(
            ATTEMPTS,
            ATTACKER,
            int(WINDOW_SECONDS),
            ALERT_THRESHOLD,
            int(alert_time - BASE_TIME),
        ),
    )
