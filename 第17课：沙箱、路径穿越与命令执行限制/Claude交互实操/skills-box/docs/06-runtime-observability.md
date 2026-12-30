# 06 · 运行时与监控

运行时与监控层负责“出问题时能看见、能限制、能追溯”。预防性控制可能被绕过，审计记录与异常检测可以缩短发现时间、保留证据并触发告警。本域实验室位于 `labs/monitoring/`，防护原语位于 `runtime/monitoring/`。

## 1. 威胁模型

- **攻击不可见**：未授权请求被业务拒绝，但没有记录任何审计事件，攻击尝试无法追溯。
- **高频失败/暴力尝试**：同一主体在短时间内反复失败（越权、登录失败、探测管理接口），缺少统计与告警。
- **日志注入与伪造**：未结构化的事件难以检索，或客户端输入未限制直接写入日志。
- **告警疲劳**：阈值过低或窗口过大产生大量误报，真正异常被淹没。
- **日志二次泄漏**：审计事件或日志中记录了明文口令、令牌（需配合 `runtime/data/masker.py`）。
- **时钟与窗口边界不清**：时间戳来源不统一，导致窗口统计不可重复。

保护对象包括：审计事件完整性、主体行为可追溯性、告警及时性与日志中的敏感数据。

## 2. 防御原理

### 2.1 结构化审计：`runtime/monitoring/audit_logger.py`

`AuditLogger` 的 `record(subject, action, result, detail="", timestamp=None)` 写入统一结构事件，必填字段为 `timestamp`（Unix 秒）、`subject`（主体）、`action`（动作）、`result`（结果），可选 `detail` 说明。事件保存在内存列表；构造时传入 `path=...` 会以 JSON Lines 追加写入本地文件，便于离线复现。`get_events(subject=None)` 与 `by_subject(subject)` 按主体精确检索，`count(...)` 统计数量；返回的是事件副本，外部修改不会污染内部记录。

### 2.2 滑动窗口检测：`runtime/monitoring/anomaly_detector.py`

`AnomalyDetector(window_seconds=60.0, threshold=3)` 按闭区间 `[now - window_seconds, now]` 统计同一主体的失败结果次数。`is_failure_result` 识别 `failure`、`failed`、`denied`、`error`、`blocked` 等字符串及布尔 `False`；`observe(event, now=None)` 直接消费审计事件，`record(...)` 写入单条事件并返回是否达到阈值；`failure_count`、`is_anomalous`、`recent_events` 提供查询。时间戳与 `now` 均可显式传入，保证测试确定性。

### 2.3 与身份层联动

`runtime/identity/auth_guard.py` 的鉴权失败与 `runtime/identity/acl_guard.py` 的越权拒绝都应记录为 `result="denied"` 的审计事件；检测到异常后把告警事件本身也写入审计日志（如 `subject="monitor", action="anomaly_alert", result="alert"`），形成“拒绝 → 记录 → 检测 → 告警 → 再记录”的闭环。

## 3. 实现流程讲解

1. **定义事件字段**：任何安全相关动作统一记录 `timestamp / subject / action / result`，补充 `detail` 说明权限不足、目标资源等上下文。
2. **记录与检索**：请求处理完成后调用 `AuditLogger.record(...)`；需要按主体复盘时调用 `by_subject(subject)`，按结果统计时调用 `count(result="denied")`。
3. **异常检测**：把审计事件交给 `AnomalyDetector.observe(event)`；窗口内同一主体失败次数达到阈值时返回 `True`，触发告警。
4. **写入告警事件**：首次触发时记录 `monitor` 主体的 `anomaly_alert` 事件，后续可接入通知、限速、临时封禁或人工响应。
5. **实验对照**：`labs/monitoring/audit_detection.py` 中 `vulnerable()` 模拟 5 次未授权管理操作无审计无告警；`defended()` 使用固定时间戳记录 5 条 `denied` 事件，检测器在第 3 次失败（`t=+2s`）触发告警并写入审计日志。

## 4. 上手

```bash
# 结构化审计记录与按主体检索
python3 -c "from runtime.monitoring import audit_logger; log=audit_logger.AuditLogger(); log.record('mallory','admin:delete','denied',timestamp=100.0); print(len(log.by_subject('mallory')), log.by_subject('mallory'))"

# 滑动窗口检测：60 秒内第 2 次失败达到阈值返回 True
python3 -c "from runtime.monitoring import anomaly_detector; d=anomaly_detector.AnomalyDetector(window_seconds=60, threshold=2); print(d.record('mallory','login','denied',timestamp=100.0), d.record('mallory','login','denied',timestamp=101.0))"

# 相关单元测试
python3 -m unittest tests.test_identity_monitoring_supply.AuditLoggerTests tests.test_identity_monitoring_supply.AnomalyDetectorTests -v
```
