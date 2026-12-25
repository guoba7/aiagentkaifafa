---
name: refund
description: 处理退货/退款申请。当用户申请退货、退款、7天无理由退货，或提到订单退款时使用。按策略规则（7天无理由、商品完好、金额 500~2500）判定：全部满足则退款，否则拒绝并逐条列出原因。支持策略版本升级与回滚演练。
---

# 退货/退款申请

## 用途
接收退货申请：查询订单 → 按规则判定 → 符合则退款，不符合则拒绝并说明原因。

## 退款规则（策略见 `versions/<当前版本>/policy.yaml`）
| 规则 | 条件 | 拒绝原因 |
|------|------|----------|
| 7天无理由 | 下单后 ≤ 7 天内申请 | 已超过 7 天无理由期限 |
| 商品完好 | 商品未拆封/未使用 | 商品不完好（已拆封/影响二次销售） |
| 金额上限 | 订单金额 ≤ 2500 | 订单金额超出上限 2500 |
| 金额下限 | 订单金额 ≥ 500 | 订单金额低于下限 500 |

**全部满足才退款**；否则拒绝，并输出**所有**不满足的原因（不是只报第一条）。

## 工作流
1. 确认订单号（由用户提供）。
2. 查询订单：`python3 scripts/query_order.py --order-id <订单号>`
3. 完整判定并退款：`python3 scripts/apply_refund.py --order-id <订单号>`
   - 通过 → 自动调用退款工具，返回退款单号
   - 不通过 → 输出所有拒绝原因
4. 向用户报告判定结果与原因。

## 命令速查
- 申请（查询 + 判定 + 退款）：`python3 scripts/apply_refund.py --order-id OK-1001`
- 仅查询订单：`python3 scripts/query_order.py --order-id OK-1001`
- 单独退款：`python3 scripts/refund.py --order-id OK-1001 --amount 1000`
- JSON 输出：任意命令追加 `--json`

## 策略版本管理（升级 / 稳定版本 / 回滚演练）
- 当前生效版本：`versions/current`；稳定版本：`versions/stable`
- 升级（新建版本并切换，可调阈值）：
  `python3 scripts/upgrade.py --max 3000 --note "上调金额上限"`
- 提升稳定版本（验证新版本无误后标记为稳定）：
  `python3 scripts/promote.py`（或 `--version v2` 指定）
- 回滚（默认切回稳定版本，可 `--version` 指定目标版本）：
  `python3 scripts/rollback.py` 或 `python3 scripts/rollback.py --version v4`
- 回滚演练（dry-run，不改状态）：`python3 scripts/drill_rollback.py`

## 后端切换
`config/settings.yaml` 中 `backend.type`：
- `mock`：内置样例订单，演练/测试用（默认）
- `real`：对接真实订单/退款 API，需配置 `real` 段与鉴权环境变量

## 样例订单（mock 后端）
| 订单号 | 场景 | 预期 |
|--------|------|------|
| OK-1001 | 3天、完好、1000 | ✅ 通过 |
| OK-1002 | 8天 | ❌ 超 7 天 |
| OK-1003 | 商品不完好 | ❌ 商品不完好 |
| OK-1004 | 3000 | ❌ 超上限 |
| OK-1005 | 300 | ❌ 低于下限 |
| OK-1006 | 9天 + 不完好 + 3000 | ❌ 多原因 |
| OK-1007 | 正好 7 天 + 2500 | ✅ 边界通过 |
| OK-1008 | 500 | ✅ 边界通过 |
