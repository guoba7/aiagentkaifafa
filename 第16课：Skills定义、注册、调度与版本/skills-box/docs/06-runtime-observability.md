# 06 · 运行时与监控

> 对应实现：`runtime/monitoring/`（`audit_logger.py`、`anomaly_detector.py`）
> 对应实验：`labs/monitoring/`（审计追踪与异常检测）

## 1. 威胁模型

前面的 5 层都可能在某个瞬间被绕过。运行时监控回答：**出事了，能不能发现？**

- **无审计**：攻击行为发生但毫无记录，事后无从追溯。
- **日志可篡改**：攻击者抹掉自己的痕迹，审计形同虚设。
- **无异常检测**：恶意行为（异常系统调用、异常出网、异常文件访问）淹没在正常流量里。

## 2. 防御原理

### 2.1 审计日志（audit_logger）
- **结构化**：每条记录含 `timestamp / actor / action / resource / result / evidence`。
- **防篡改（tamper-evident）**：每条日志带 `hash`，且 `hash` 链式依赖上一条——
  篡改任意一条，后续所有哈希对不上，可被检测出来。

```
hash_n = H(entry_n || hash_{n-1})   # 哈希链
```

### 2.2 异常检测（anomaly_detector）
- 先建立**行为基线**（正常时段内各事件的频率均值/方差）。
- 运行时用 **z-score** 判断新观测是否显著偏离基线（|z| > 阈值 → 告警）。

```
z = (x - μ) / σ
|z| > threshold  → 异常
```

## 3. 实现流程讲解

`audit_logger.py` 的核心：

```
append(entry)
  ├─ entry 序列化 + 计算 hash = sha256(entry || prev_hash)
  ├─ 追加写入，保存 prev_hash 用于下一条
  └─ verify_chain() 时重算整条链，任一不匹配 → 判定被篡改
```

`anomaly_detector.py` 的核心：

```
detect(new_observation)
  ├─ 用滑动窗口维护 μ、σ（增量计算，无需存全部历史）
  ├─ 计算 z = (x - μ) / σ
  └─ |z| > threshold → 返回 ANOMALY + 偏离程度
```

## 4. 上手

```bash
python3 -m unittest tests.test_guards -v
```

详细演示见 `labs/monitoring/`。
