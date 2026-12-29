# 第16课：Skills定义、注册、调度与版本

- **课程名称**：Skills：定义、注册、调度与版本
- **所属模块**：模块三 · MCP、Skills 与沙箱
- **对应节次**：3-3 节
- **课程观看链接**：https://kj7tb.xetslk.com/sl/4lysGZ
- **课件**：[第16课 Skills定义注册调度与版本.pdf](./第16课%20Skills定义注册调度与版本.pdf)
- **课件与课件源**：[飞书学习资料库](https://my.feishu.cn/docx/Q26rdFQ9Jo7SXRxgvAdcUCg7nJd)（在对应节次查看课件）
- **课件代码**：[`skills/refund/SKILL.md`](./skills/refund/SKILL.md)（课件自带示例 Skill，全部文件链接见下方「完整文件引用」）

## 实操内容概览

本课通过 **真实的 Claude Code + DeepSeek V4.1 Flash 会话**完成了两个 Skill 的「脚手架生成 → 五标准字段定义 → 边界校验 → 测试 → 注册/调度/回滚 → 直接使用」全流程，均位于 [`Claude交互实操/`](./Claude交互实操/after-sales-rule/SKILL.md)（含 `after-sales-rule` 与 `coupon-issue` 两个 Skill）下，与课件原有 `skills/` 完全隔离；目录与代码见下方「完整文件引用」。

| Skill | 说明 | SKILL.md | 执行流程文档 | 5 轮提示词与输出原文 |
| --- | --- | --- | --- | --- |
| [`after-sales-rule`](./Claude交互实操/after-sales-rule/SKILL.md) | 第16课实操「售后退货审核」 | [SKILL.md](./Claude交互实操/after-sales-rule/SKILL.md) · [skill.json](./Claude交互实操/after-sales-rule/skill.json) | [第16课Claude交互执行流程文档.md](./Claude交互实操/after-sales-rule/第16课Claude交互执行流程文档.md) | [5轮Claude交互提示词与输出原文.md](./Claude交互实操/after-sales-rule/5轮Claude交互提示词与输出原文.md) |
| [`coupon-issue`](./Claude交互实操/coupon-issue/SKILL.md) | 课后实践作业「优惠券发放」 | [SKILL.md](./Claude交互实操/coupon-issue/SKILL.md) · [skill.json](./Claude交互实操/coupon-issue/skill.json) | [优惠券发放Claude交互执行流程文档.md](./Claude交互实操/coupon-issue/优惠券发放Claude交互执行流程文档.md) | [5轮Claude交互提示词与输出原文.md](./Claude交互实操/coupon-issue/5轮Claude交互提示词与输出原文.md) |

每个 Skill 目录结构与课件示例 [`skills/refund`](./skills/refund/SKILL.md)（课件代码，共 24 个文件，链接见下方「完整文件引用」）对齐，包含 `config/`、`scripts/`、`tools/`、`tests/`、`versions/`、`registry/`、`logs/`；完整会话日志（`prompt-01.txt` ~ `prompt-05.txt`、`turn-01.json` ~ `turn-05.json`）见对应 `logs/` 目录。

## 完整文件引用

> 以下链接覆盖 `skills/refund`（课件代码）与 `Claude交互实操/` 下两个 Skill 的**全部文件**（不含 `.DS_Store` 与 `__pycache__`），与磁盘实际文件一一对应。

### `skills/refund` — 课件代码（共 24 个文件）

> 这是**课件自带**的示例 Skill（`skills/refund`），与上方两个实操 Skill 相互独立、未改动；仅作课件代码参考与结构对照。

- **顶层文件**（Skill 定义）：[SKILL.md](./skills/refund/SKILL.md)
- **config/**（运行配置）：[config/settings.yaml](./skills/refund/config/settings.yaml)
- **scripts/**（命令行脚本）：[scripts/apply_refund.py](./skills/refund/scripts/apply_refund.py) · [scripts/drill_rollback.py](./skills/refund/scripts/drill_rollback.py) · [scripts/promote.py](./skills/refund/scripts/promote.py) · [scripts/query_order.py](./skills/refund/scripts/query_order.py) · [scripts/refund.py](./skills/refund/scripts/refund.py) · [scripts/rollback.py](./skills/refund/scripts/rollback.py) · [scripts/upgrade.py](./skills/refund/scripts/upgrade.py)
- **tools/**（工具层与判定引擎）：[tools/__init__.py](./skills/refund/tools/__init__.py) · [tools/backend.py](./skills/refund/tools/backend.py) · [tools/decide.py](./skills/refund/tools/decide.py) · [tools/errors.py](./skills/refund/tools/errors.py) · [tools/mock_backend.py](./skills/refund/tools/mock_backend.py) · [tools/policy.py](./skills/refund/tools/policy.py) · [tools/real_backend.py](./skills/refund/tools/real_backend.py)
- **tests/**（测试用例）：[tests/test_decide.py](./skills/refund/tests/test_decide.py)
- **versions/**（策略版本与版本指针）：[versions/current](./skills/refund/versions/current) · [versions/stable](./skills/refund/versions/stable) · [versions/v1/policy.yaml](./skills/refund/versions/v1/policy.yaml) · [versions/v2/policy.yaml](./skills/refund/versions/v2/policy.yaml) · [versions/v3/policy.yaml](./skills/refund/versions/v3/policy.yaml) · [versions/v4/policy.yaml](./skills/refund/versions/v4/policy.yaml) · [versions/v5/policy.yaml](./skills/refund/versions/v5/policy.yaml)

### `after-sales-rule` — 售后退货审核（共 43 个文件）

- **顶层文件**（技能本体定义与本文档）：[5轮Claude交互提示词与输出原文.md](./Claude交互实操/after-sales-rule/5轮Claude交互提示词与输出原文.md) · [SKILL.md](./Claude交互实操/after-sales-rule/SKILL.md) · [skill.json](./Claude交互实操/after-sales-rule/skill.json) · [第16课Claude交互执行流程文档.md](./Claude交互实操/after-sales-rule/第16课Claude交互执行流程文档.md)
- **config/**（运行配置）：[config/settings.yaml](./Claude交互实操/after-sales-rule/config/settings.yaml)
- **scripts/**（命令行脚本）：[scripts/apply_refund.py](./Claude交互实操/after-sales-rule/scripts/apply_refund.py) · [scripts/drill_rollback.py](./Claude交互实操/after-sales-rule/scripts/drill_rollback.py) · [scripts/promote.py](./Claude交互实操/after-sales-rule/scripts/promote.py) · [scripts/query_order.py](./Claude交互实操/after-sales-rule/scripts/query_order.py) · [scripts/refund.py](./Claude交互实操/after-sales-rule/scripts/refund.py) · [scripts/rollback.py](./Claude交互实操/after-sales-rule/scripts/rollback.py) · [scripts/upgrade.py](./Claude交互实操/after-sales-rule/scripts/upgrade.py)
- **tools/**（工具层与判定引擎）：[tools/__init__.py](./Claude交互实操/after-sales-rule/tools/__init__.py) · [tools/backend.py](./Claude交互实操/after-sales-rule/tools/backend.py) · [tools/decide.py](./Claude交互实操/after-sales-rule/tools/decide.py) · [tools/errors.py](./Claude交互实操/after-sales-rule/tools/errors.py) · [tools/mock_backend.py](./Claude交互实操/after-sales-rule/tools/mock_backend.py) · [tools/policy.py](./Claude交互实操/after-sales-rule/tools/policy.py) · [tools/real_backend.py](./Claude交互实操/after-sales-rule/tools/real_backend.py)
- **tests/**（测试用例）：[tests/test_decide.py](./Claude交互实操/after-sales-rule/tests/test_decide.py)
- **versions/**（策略版本与版本指针）：[versions/1.0.0/policy.json](./Claude交互实操/after-sales-rule/versions/1.0.0/policy.json) · [versions/1.0.1/policy.json](./Claude交互实操/after-sales-rule/versions/1.0.1/policy.json) · [versions/current](./Claude交互实操/after-sales-rule/versions/current) · [versions/stable](./Claude交互实操/after-sales-rule/versions/stable)
- **registry/**（注册、调度与版本管理）：[registry/dispatcher.py](./Claude交互实操/after-sales-rule/registry/dispatcher.py) · [registry/registry.json](./Claude交互实操/after-sales-rule/registry/registry.json) · [registry/version_manager.py](./Claude交互实操/after-sales-rule/registry/version_manager.py)
- **logs/**（5 轮真实会话日志）：[logs/06-registration.log](./Claude交互实操/after-sales-rule/logs/06-registration.log) · [logs/prompt-01.txt](./Claude交互实操/after-sales-rule/logs/prompt-01.txt) · [logs/prompt-02.txt](./Claude交互实操/after-sales-rule/logs/prompt-02.txt) · [logs/prompt-03.txt](./Claude交互实操/after-sales-rule/logs/prompt-03.txt) · [logs/prompt-04.txt](./Claude交互实操/after-sales-rule/logs/prompt-04.txt) · [logs/prompt-05.txt](./Claude交互实操/after-sales-rule/logs/prompt-05.txt) · [logs/turn-01.err](./Claude交互实操/after-sales-rule/logs/turn-01.err) · [logs/turn-01.json](./Claude交互实操/after-sales-rule/logs/turn-01.json) · [logs/turn-02.err](./Claude交互实操/after-sales-rule/logs/turn-02.err) · [logs/turn-02.json](./Claude交互实操/after-sales-rule/logs/turn-02.json) · [logs/turn-03.err](./Claude交互实操/after-sales-rule/logs/turn-03.err) · [logs/turn-03.json](./Claude交互实操/after-sales-rule/logs/turn-03.json) · [logs/turn-04.err](./Claude交互实操/after-sales-rule/logs/turn-04.err) · [logs/turn-04.json](./Claude交互实操/after-sales-rule/logs/turn-04.json) · [logs/turn-05.err](./Claude交互实操/after-sales-rule/logs/turn-05.err) · [logs/turn-05.json](./Claude交互实操/after-sales-rule/logs/turn-05.json)

### `coupon-issue` — 优惠券发放（课后实践作业）（共 44 个文件）

- **顶层文件**（技能本体定义与本文档）：[5轮Claude交互提示词与输出原文.md](./Claude交互实操/coupon-issue/5轮Claude交互提示词与输出原文.md) · [SKILL.md](./Claude交互实操/coupon-issue/SKILL.md) · [skill.json](./Claude交互实操/coupon-issue/skill.json) · [优惠券发放Claude交互执行流程文档.md](./Claude交互实操/coupon-issue/优惠券发放Claude交互执行流程文档.md)
- **config/**（运行配置）：[config/settings.yaml](./Claude交互实操/coupon-issue/config/settings.yaml)
- **scripts/**（命令行脚本）：[scripts/drill_rollback.py](./Claude交互实操/coupon-issue/scripts/drill_rollback.py) · [scripts/issue_coupon.py](./Claude交互实操/coupon-issue/scripts/issue_coupon.py) · [scripts/query_coupon.py](./Claude交互实操/coupon-issue/scripts/query_coupon.py) · [scripts/query_user.py](./Claude交互实操/coupon-issue/scripts/query_user.py) · [scripts/reset_ledger.py](./Claude交互实操/coupon-issue/scripts/reset_ledger.py)
- **tools/**（工具层与判定引擎）：[tools/__init__.py](./Claude交互实操/coupon-issue/tools/__init__.py) · [tools/backend.py](./Claude交互实操/coupon-issue/tools/backend.py) · [tools/decide.py](./Claude交互实操/coupon-issue/tools/decide.py) · [tools/errors.py](./Claude交互实操/coupon-issue/tools/errors.py) · [tools/mock_backend.py](./Claude交互实操/coupon-issue/tools/mock_backend.py) · [tools/policy.py](./Claude交互实操/coupon-issue/tools/policy.py) · [tools/real_backend.py](./Claude交互实操/coupon-issue/tools/real_backend.py)
- **tests/**（测试用例）：[tests/test_decide.py](./Claude交互实操/coupon-issue/tests/test_decide.py)
- **versions/**（策略版本与版本指针）：[versions/1.0.0/policy.json](./Claude交互实操/coupon-issue/versions/1.0.0/policy.json) · [versions/1.0.1/policy.json](./Claude交互实操/coupon-issue/versions/1.0.1/policy.json) · [versions/current](./Claude交互实操/coupon-issue/versions/current) · [versions/stable](./Claude交互实操/coupon-issue/versions/stable)
- **registry/**（注册、调度与版本管理）：[registry/after-sales-rule.SKILL.md](./Claude交互实操/coupon-issue/registry/after-sales-rule.SKILL.md) · [registry/dispatcher.py](./Claude交互实操/coupon-issue/registry/dispatcher.py) · [registry/registry.json](./Claude交互实操/coupon-issue/registry/registry.json) · [registry/version_manager.py](./Claude交互实操/coupon-issue/registry/version_manager.py)
- **data/**（运行数据（领取账本））：[data/claims.json](./Claude交互实操/coupon-issue/data/claims.json)
- **logs/**（5 轮真实会话日志）：[logs/prompt-01.txt](./Claude交互实操/coupon-issue/logs/prompt-01.txt) · [logs/prompt-02.txt](./Claude交互实操/coupon-issue/logs/prompt-02.txt) · [logs/prompt-03.txt](./Claude交互实操/coupon-issue/logs/prompt-03.txt) · [logs/prompt-04.txt](./Claude交互实操/coupon-issue/logs/prompt-04.txt) · [logs/prompt-05.txt](./Claude交互实操/coupon-issue/logs/prompt-05.txt) · [logs/turn-01.err](./Claude交互实操/coupon-issue/logs/turn-01.err) · [logs/turn-01.json](./Claude交互实操/coupon-issue/logs/turn-01.json) · [logs/turn-02.err](./Claude交互实操/coupon-issue/logs/turn-02.err) · [logs/turn-02.json](./Claude交互实操/coupon-issue/logs/turn-02.json) · [logs/turn-03.err](./Claude交互实操/coupon-issue/logs/turn-03.err) · [logs/turn-03.json](./Claude交互实操/coupon-issue/logs/turn-03.json) · [logs/turn-04.err](./Claude交互实操/coupon-issue/logs/turn-04.err) · [logs/turn-04.json](./Claude交互实操/coupon-issue/logs/turn-04.json) · [logs/turn-05.err](./Claude交互实操/coupon-issue/logs/turn-05.err) · [logs/turn-05.json](./Claude交互实操/coupon-issue/logs/turn-05.json)
- **.claude/**（Claude Code 项目级注册入口）：[.claude/skills/coupon-issue/SKILL.md](./Claude交互实操/coupon-issue/.claude/skills/coupon-issue/SKILL.md) · [.claude/skills/coupon-issue/skill.json](./Claude交互实操/coupon-issue/.claude/skills/coupon-issue/skill.json)

## 快速复现

两个 Skill 均可直接复跑测试与回滚演练：

```bash
# 售后退货审核 Skill
cd "Claude交互实操/after-sales-rule"
python3 -m unittest discover -s tests -v
python3 scripts/drill_rollback.py

# 优惠券发放 Skill
cd "../coupon-issue"
python3 -m unittest discover -s tests -v
python3 scripts/drill_rollback.py
```

## 说明

本目录由课程目录结构初始化，课程资料（课件 / 教材 / 源码）已补充。观看课程请点击上方「课程观看链接」；课件请至「课件」或飞书学习资料库对应节次浏览；两个 Skill 的实操入口见上表。
