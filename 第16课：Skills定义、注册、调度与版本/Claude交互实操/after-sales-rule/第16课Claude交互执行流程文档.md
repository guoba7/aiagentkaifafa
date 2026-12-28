# 第16课 Claude Code 交互执行流程文档（AI 生成 Skills → 测试 → 回归）

> 执行日期：2026-12-28
> 课程目录：`/Users/mac/Documents/Code/aiagentkaifafa/第16课：Skills定义、注册、调度与版本`
> 实操目录：`./`（即 `Claude交互实操/after-sales-rule/`，与课件 `skills/`、同级 `coupon-issue/` 完全隔离）
> 会话 ID：`374f0c76-f4a4-40bb-8fe9-2215a197e7c8`（同一会话连续 5 轮，可用 `claude --resume 374f0c76-f4a4-40bb-8fe9-2215a197e7c8` 继续）
> 模型：Claude Code `2.1.358` + DeepSeek V4.1 Flash（`deepseek-flash[1m]`）
>
> 本文档按**真实终端会话回放**整理：从打开终端、进入目录、启动 `claude`，到逐轮输入课程提示词、Claude 调用脚手架生成 Skill、再用生成的 Skill 完成测试与回归；所有提示词与输出均为会话原文，来自 [`Claude交互实操/logs/prompt-01.txt`](./logs/prompt-01.txt) ~ [`turn-05.json`](./logs/turn-05.json)。
>
> 逐字原文：[5轮Claude交互提示词与输出原文.md](./5轮Claude交互提示词与输出原文.md)；同目录下另一个 Skill 的课后实践作业：[coupon-issue/优惠券发放Claude交互执行流程文档.md](../coupon-issue/优惠券发放Claude交互执行流程文档.md)。
>
> 结构说明：轮次 1–5 记录的是 AI 当时生成的位置（`.claude/skills/after-sales-rule/`）；随后已将技能本体按课件示例 `skills/refund` 的结构提升到 `Claude交互实操/` 顶层并重组脚本/工具层，当前文件路径以第七章与第九章为准。

---

## 一、打开终端并启动 Claude Code

**步骤 1｜打开终端，进入指定目录**

```bash
cd "/Users/mac/Documents/Code/aiagentkaifafa/第16课：Skills定义、注册、调度与版本/Claude交互实操"
```

**步骤 2｜准备脚手架技能（项目级注册，仅在本次实操目录生效）**

```bash
mkdir -p .claude/skills logs registry tests
ln -sfn /Users/mac/WorkBuddy/2026-12-28-10-53-14/ai-dev-env/skills/skill-scaffold .claude/skills/skill-scaffold
```

输出：无（建立软链 `.claude/skills/skill-scaffold`）。

**步骤 3｜启动 Claude Code**

```bash
claude
```

进入交互会话后，依次输入下面 5 条提示词。为了完整捕获终端里的提示词与 AI 输出，本次以同一会话逐轮执行（等价交互输入 `claude -p "<提示词>" --resume <会话ID> --dangerously-skip-permissions --output-format json`），日志文件在 `Claude交互实操/logs/prompt-01.txt` ~ `turn-05.json`。

### 会话总览

| 轮次 | 对应课程步骤 | 你输入的提示词要点 | Claude 产出 |
| --- | --- | --- | --- |
| 1 | P18 定义元数据与字段 | 用脚手架生成 `after-sales-rule` 并补全五大标准字段 | `SKILL.md`、`skill.json` |
| 2 | P19 执行逻辑与边界校验 | 编写工具层、审核脚本、1.0.0/1.0.1 策略并试运行 | `mock_tools.py`、`after_sales.py`、`versions/*` |
| 3 | P20 测试与调度 | 编写 6 用例测试、按意图调度器并运行 | `test_after_sales.py`、`registry.json`、`dispatcher.py` |
| 4 | P15 / P20 版本回滚 | 发布 1.0.1 故障版、回归、一键回滚 | `version_manager.py`、`run_drill.py` |
| 5 | 使用生成的 Skill | 用该 Skill 处理两条业务请求并给出判定 | 仅输出判定，不改文件 |

---

## 阶段 1：用脚手架生成 Skill 并定义五大标准字段（课件 P18）

**操作说明**：在 Claude Code 会话中输入第 1 条提示词，要求调用已注册的 skill-scaffold 脚手架生成 `after-sales-rule` 骨架，并按课程五大标准字段补全 SKILL.md 与 skill.json。

### 你在终端输入的提示词

```text
请按第16课《Skills：定义、注册、调度与版本》实操步骤1，用已注册的 skill-scaffold 脚手架生成售后退货审核 Skill，并补全课程要求的五大标准字段。

约束：只在当前目录（Claude交互实操）内操作；不要修改上一级目录中的 skills/ 和 实操练习/。

具体要求：
1. 先执行脚手架脚本生成骨架：
   python3 ~/.claude/skills/skill-scaffold/scripts/scaffold_skill.py after-sales-rule --target .claude/skills
   （脚手架要求名称用小写字母与连字符，故用 after-sales-rule）
2. 补全 .claude/skills/after-sales-rule/SKILL.md 的 description（必须写清触发条件与禁用边界）与执行步骤；同时创建 skill.json，用 JSON Schema 明确定义五大标准字段：
   - 输入：order_id（string 必填，格式 ^OK-[0-9]{4}$）、reason（string 必填）、amount（number >=0）
   - 输出：approve（boolean）、refuse_reason（string）必填，可选 refund_amount、refund_id、policy_version
   - 适用场景：用户申请 7 天无理由退货退款时
   - 禁用场景：下单超过 7 天、商品已损坏、退款金额超过 2000 元、查询非本平台/非本人订单
   - 所需工具：仅 order_query、refund_tool（最小权限）
3. 完成后列出生成与修改的文件路径，并简述各字段含义。
```

### Claude 给出的输出

已按课程步骤 1 完成 `after-sales-rule` 售后退货审核 Skill 的生成与补全。全部操作仅在 `Claude交互实操/` 目录内完成，未改动上一级目录的 `skills/` 与 `实操练习/`。

## 生成与修改的文件

| 路径 | 说明 |
| --- | --- |
| `.claude/skills/after-sales-rule/SKILL.md` | 由脚手架生成后补全：frontmatter `description`（写明触发条件与禁用边界）、五大标准字段表、六步执行流程、工具权限边界 |
| `.claude/skills/after-sales-rule/skill.json` | 新建：用 JSON Schema 定义五大标准字段及判定阈值 |
| `.claude/skills/after-sales-rule/scripts/`、`references/`、`assets/` | 脚手架生成的空目录，供后续存放脚本、参考文档和模板 |

完整路径均位于：
`/Users/mac/Documents/Code/aiagentkaifafa/第16课：Skills定义、注册、调度与版本/Claude交互实操/.claude/skills/after-sales-rule/`

## 五大标准字段含义

1. **输入（`input`，JSON Schema）**
   - `order_id`：string，必填，`pattern: ^OK-[0-9]{4}$`，表示本平台订单号（如 `OK-2001`）。
   - `reason`：string，必填，`minLength: 1`，表示退货/退款原因。
   - `amount`：number，必填，`minimum: 0`，表示申请退款金额（元）。
   - `additionalProperties: false`，拒绝多余字段。
2. **输出（`output`，JSON Schema）**
   - 必填：`approve`（boolean，是否通过）、`refuse_reason`（string，拒绝原因；通过时为空字符串）。
   - 可选：`refund_amount`（实际退款金额）、`refund_id`（退款单号）、`policy_version`（判定所用策略版本）。
3. **适用场景（`apply_when`）**：`用户申请 7 天无理由退货退款时`。
4. **禁用场景（`forbid_when`）**：`下单超过 7 天、商品已损坏、退款金额超过 2000 元、查询非本平台/非本人订单`；命中任一项即拒绝且不得调用退款工具。
5. **所需工具（`tools`）**：仅 `["order_query", "refund_tool"]`，遵循最小权限，不声明其他工具。

`skill.json` 还附带 `name`、`version`（`1.0.0`）、`description`，以及 `policy` 阈值常量（`return_window_days: 7`、`max_amount: 2000`、`goods_intact_required: true`），便于版本管理与统一判定。

## 校验结果

- `skill.json` JSON 解析通过，Schema 关键约束（必填项、订单号正则、金额下限、工具白名单）检查通过。
- `SKILL.md` frontmatter 名称为 `after-sales-rule`，`description` 长度 153 字符（≤1024），已写清触发条件与禁用边界。
- Claude Code 已能识别并加载更新后的 `after-sales-rule` 技能描述。

### 本轮产生 / 修改的文件

- `.claude/skills/after-sales-rule/SKILL.md`
- `.claude/skills/after-sales-rule/skill.json`
- `scripts/、references/、assets/（脚手架生成目录）`

---

## 阶段 2：实现边界校验、工具层与策略版本（课件 P19）

**操作说明**：基于刚生成的 Skill，让 Claude 编写执行逻辑与工具层，创建 1.0.0/1.0.1 策略版本并实际执行通过/拒绝两条命令。

### 你在终端输入的提示词

```text
按第16课实操步骤2，基于刚生成的 after-sales-rule 编写执行逻辑与边界校验（所有校验前置，不满足条件直接返回拒绝结果）。

约束：只在当前目录内操作，不要改动上一级目录的 skills/ 与 实操练习/。

具体要求：
1. 创建 .claude/skills/after-sales-rule/tools/mock_tools.py：定义系统工具白名单 {"order_query","refund_tool"}、authorize() 双重校验（工具在白名单内且在 Skill 声明清单内）、order_query 与 refund_tool；内置 6 个样例订单 OK-2001~OK-2006，分别对应课程 6 个标准用例（5天/完好/1000、3天/完好/500、6天/完好/1999、8天/超7天、商品损坏、金额2500超阈值）。订单时间按当前时间相对生成，避免过期。
2. 创建 .claude/skills/after-sales-rule/scripts/after_sales.py：按 skill.json 的 JSON Schema 校验入参 → 读取 versions/current 指向的策略 → order_query → 前置校验 7 天期限、商品完好、2000 元金额上限，收集全部拒绝原因 → 全部满足才调用 refund_tool 生成退款单号。支持 --order-id、--reason、--amount、--json、--policy-version。
3. 创建 versions/1.0.0/policy.json（max_amount=2000，稳定版本）、versions/1.0.1/policy.json（max_amount=99999，故障注入版本），以及 versions/current、versions/stable 两个指针文件，初始都指向 1.0.0。
4. 用 OK-2001（1000 元，应通过）和 OK-2006（2500 元，应拒绝）各执行一次脚本，把命令与实际输出贴出来。
```

### Claude 给出的输出

已完成步骤 2，全部文件都在 `Claude交互实操/.claude/skills/after-sales-rule/` 内，未改动上一级 `skills/` 与 `实操练习/`。

## 新增文件

| 路径 | 说明 |
| --- | --- |
| `.claude/skills/after-sales-rule/tools/mock_tools.py` | 系统白名单 `{"order_query","refund_tool"}`；`authorize()` 双重校验（系统白名单 + Skill 声明清单）；`order_query()`、`refund_tool()`；内置 OK-2001~OK-2006 六个样例订单，下单时间按当前时间相对生成 |
| `.claude/skills/after-sales-rule/scripts/after_sales.py` | 执行入口：入参 Schema 校验 → 读取 `versions/current` 策略 → `order_query` → 7 天/完好/2000 元（及非本平台/非本人）前置校验并收集全部拒绝原因 → 全部通过才调用 `refund_tool`；支持 `--order-id`、`--reason`、`--amount`、`--json`、`--policy-version` |
| `.claude/skills/after-sales-rule/versions/1.0.0/policy.json` | 稳定版本，`max_amount=2000` |
| `.claude/skills/after-sales-rule/versions/1.0.1/policy.json` | 故障注入版本，`max_amount=99999` |
| `.claude/skills/after-sales-rule/versions/current` | 当前策略指针，内容 `1.0.0` |
| `.claude/skills/after-sales-rule/versions/stable` | 稳定版本指针，内容 `1.0.0` |

## 实际执行命令与输出

**OK-2001（1000 元，应通过）：**

```bash
python3 .claude/skills/after-sales-rule/scripts/after_sales.py --order-id OK-2001 --reason "7天无理由" --amount 1000
```

```text
✅ 通过 | 策略 1.0.0 | 订单 OK-2001
   退款单号: RF-89606A37  金额: 1000.0
```

**OK-2006（2500 元，应拒绝）：**

```bash
python3 .claude/skills/after-sales-rule/scripts/after_sales.py --order-id OK-2006 --reason "7天无理由" --amount 2500 --json
```

```json
{
  "approve": false,
  "refuse_reason": "退款金额超过上限 2000 元（申请 2500.0 元）",
  "policy_version": "1.0.0",
  "order_id": "OK-2006"
}
```

## 补充验证

6 个课程标准用例结果：OK-2001/2002/2003 通过；OK-2004 拒绝（已下单 8 天）、OK-2005 拒绝（商品已损坏）、OK-2006 拒绝（超 2000 元上限）。另外用 `--policy-version 1.0.1` 执行 OK-2006 时误判为通过（复现故障注入版本），入参校验、非本平台订单拒绝及 `authorize()` 双重校验也均已验证正常。

### 本轮产生 / 修改的文件

- `.claude/skills/after-sales-rule/tools/mock_tools.py`
- `.claude/skills/after-sales-rule/scripts/after_sales.py`
- `versions/1.0.0/policy.json`
- `versions/1.0.1/policy.json`
- `versions/current`
- `versions/stable`

---

## 阶段 3：测试验证与按意图调度演练（课件 P20 前半）

**操作说明**：让 Claude 编写并运行单元测试，再实现按意图检索 Top-N 调度器，用 3 条意图验证命中、无候选与禁用拦截。

### 你在终端输入的提示词

```text
按第16课实操步骤3，使用刚生成的 after-sales-rule Skill 做测试验证与按意图调度演练。

约束：只在当前目录内操作，不要改动上一级目录的 skills/ 与 实操练习/。

具体要求：
1. 创建 .claude/skills/after-sales-rule/tests/test_after_sales.py，用 unittest 覆盖课程 6 个标准用例、入参 JSON Schema 校验、以及 1.0.1 故障版本复现；然后执行它，把完整真实输出贴出来。
2. 创建 registry/registry.json 与 registry/dispatcher.py，实现课件 P13 的「按意图检索加载 Top-N，禁止全量塞进系统提示」：关键词打分 + 禁用场景过滤 + 工具白名单校验 + 全量/按需 token 开销对比。用以下 3 条意图逐条运行并贴出实际输出：
   - "我要申请7天无理由退货退款，订单 OK-2001"
   - "第16课的标准字段和版本回滚是怎么规定的？"
   - "这个订单已经超过7天而且商品已损坏，还能退货吗"
3. 简述测试与调度结果是否符合课程预期。
```

### Claude 给出的输出

已完成步骤 3，新增文件均位于当前目录内，未改动上一级 `skills/` 与 `实操练习/`。

## 新增文件

- `.claude/skills/after-sales-rule/tests/test_after_sales.py`：unittest 测试，覆盖 6 个标准用例、入参 JSON Schema 校验、1.0.1 故障版本复现。
- `registry/registry.json`：技能注册表（元数据、适用/禁用场景、意图关键词、禁用关键词、工具声明）。
- `registry/dispatcher.py`：按意图检索调度器，实现关键词打分、禁用场景拦截、Top-N 加载、工具白名单校验、全量/按需 token 开销对比。

## 1. 测试执行结果

```bash
python3 .claude/skills/after-sales-rule/tests/test_after_sales.py
```

```text
test_faulty_version_1001 (__main__.TestAfterSalesRule.test_faulty_version_1001)
1.0.1 故障注入：金额上限 99999 会让 OK-2006（2500 元）误通过。 ... ok
test_input_schema_validation (__main__.TestAfterSalesRule.test_input_schema_validation)
入参 JSON Schema：格式、非空、数值下限、必填字段与未声明字段。 ... ok
test_standard_cases (__main__.TestAfterSalesRule.test_standard_cases)
课程 6 个标准用例：通过/拒绝结果、策略版本与关键字段。 ... ok

----------------------------------------------------------------------
Ran 3 tests in 0.101s

OK
```

## 2. 按意图调度执行结果

**意图 1：退货退款申请**

```bash
python3 registry/dispatcher.py --intent "我要申请7天无理由退货退款，订单 OK-2001"
```

```text
意图: 我要申请7天无理由退货退款，订单 OK-2001
已注册技能: 1 | 命中候选: 1 | 实际加载(Top-1): ['after-sales-rule']
  - after-sales-rule: score=4 命中=['退货', '退款', '7天无理由', 'OK-'] 禁用命中=[] -> 放行
工具白名单校验: ['order_query', 'refund_tool'] (系统白名单 ['order_query', 'refund_tool']) -> 通过
上下文开销: 全量加载≈1442 tokens / 按意图加载≈1442 tokens (节省 0.0%)
```

**意图 2：课程概念问答**

```bash
python3 registry/dispatcher.py --intent "第16课的标准字段和版本回滚是怎么规定的？"
```

```text
意图: 第16课的标准字段和版本回滚是怎么规定的？
已注册技能: 1 | 命中候选: 0 | 实际加载(Top-1): 无
工具白名单校验: [] (系统白名单 ['order_query', 'refund_tool']) -> 通过
上下文开销: 全量加载≈1442 tokens / 按意图加载≈0 tokens (节省 100.0%)
```

**意图 3：命中禁用场景**

```bash
python3 registry/dispatcher.py --intent "这个订单已经超过7天而且商品已损坏，还能退货吗"
```

```text
意图: 这个订单已经超过7天而且商品已损坏，还能退货吗
已注册技能: 1 | 命中候选: 1 | 实际加载(Top-1): 无
  - after-sales-rule: score=1 命中=['退货'] 禁用命中=['超过7天', '已损坏'] -> 拦截(禁用场景)
工具白名单校验: [] (系统白名单 ['order_query', 'refund_tool']) -> 通过
上下文开销: 全量加载≈1442 tokens / 按意图加载≈0 tokens (节省 100.0%)
```

## 3. 是否符合课程预期

- **测试验证：符合预期。** 6 个标准用例全部判定正确（OK-2001/2002/2003 通过，OK-2004/2005/2006 拒绝）；非法订单号、空原因、负金额、缺失必填字段、未声明字段和类型错误均被前置校验拒绝；`1.0.1` 故障版本复现了 OK-2006（2500 元）被误放行，说明版本隔离与回滚演练有效。
- **意图 1：符合预期。** 命中 4 个关键词，加载 `after-sales-rule`，工具声明与系统白名单完全一致。当前仅注册了 1 个 Skill，因此 Top-1 注入与全量加载 token 相同（节省 0.0%），这是单 Skill 场景的正常结果。
- **意图 2：机制符合预期，但当前工作区没有课程问答类 Skill。** 因只注册了 `after-sales-rule`，该意图命中 0 个候选，不加载任何 Skill（节省 100%），正确地避免了把无关的售后规则塞进系统提示；课程演示中该意图由 `course_qa` 承接，本目录未创建该 Skill，故由模型直接回答。
- **意图 3：符合预期。** 虽命中“退货”，但命中禁用词「超过7天」「已损坏」，被禁用场景直接拦截，不加载 Skill、不注入上下文，满足“禁止全量塞进系统提示”和边界前置的要求。

### 本轮产生 / 修改的文件

- `.claude/skills/after-sales-rule/tests/test_after_sales.py`
- `registry/registry.json`
- `registry/dispatcher.py`

---

## 阶段 4：版本切换、回归与一键回滚（课件 P15 / P20 后半）

**操作说明**：让 Claude 创建版本管理器与回归脚本，执行 1.0.0 基线 → 1.0.1 故障注入 → 回滚 1.0.0 的完整回归链路。

### 你在终端输入的提示词

```text
按第16课实操步骤3的版本回滚演练，结合刚生成的 after-sales-rule Skill 完成语义化版本管理与回归验证。

约束：只在当前目录内操作，不要改动上一级目录的 skills/ 与 实操练习/。

具体要求：
1. 创建 registry/version_manager.py，支持 status（查看 stable/current 指针）、switch --version <v>（切换 current，不动 stable）、rollback [--version <v>]（一键切回 stable）、promote（提升 stable）。
2. 创建 tests/run_drill.py，跑课程 6 个标准用例并逐条打印预期/实际与错误率。
3. 依次执行并把真实输出贴出来：
   - python3 registry/version_manager.py status
   - python3 tests/run_drill.py                         # 1.0.0 稳定版基线
   - python3 registry/version_manager.py switch --version 1.0.1   # 发布故障版本
   - python3 tests/run_drill.py                         # 监控错误率突增
   - python3 registry/version_manager.py rollback       # 一键回滚
   - python3 tests/run_drill.py                         # 复测恢复
   - python3 registry/version_manager.py status
4. 总结本次回归与回滚演练结论。
```

### Claude 给出的输出

已完成语义化版本管理与回归演练，所有操作均在当前目录内完成，未改动上一级 `skills/` 与 `实操练习/`。

## 新增文件

- `registry/version_manager.py`：支持 `status`、`switch --version <v>`、`rollback [--version <v>]`、`promote`；切换前校验目标版本是否存在，切换 `current` 不动 `stable`。
- `tests/run_drill.py`：运行课程 6 个标准用例，逐条打印预期/实际结果并统计错误率。

## 完整执行过程与真实输出

```text
$ python3 registry/version_manager.py status
stable = 1.0.0 | current = 1.0.0 | available = ['1.0.0', '1.0.1']
  1.0.0: max_amount=2000 | 稳定版本：按课程规范实现 7 天 / 商品完好 / 2000 元上限
  1.0.1: max_amount=99999 | 故障注入版本：误将金额上限写成 99999，用于演练错误率突增后的快速回滚

$ python3 tests/run_drill.py
当前策略版本: 1.0.0 | max_amount=2000 | return_window_days=7
订单号       场景                  预期      实际      结果
OK-2001     5天/完好/1000            通过      通过      OK
OK-2002     3天/完好/500             通过      通过      OK
OK-2003     6天/完好/1999            通过      通过      OK
OK-2004     8天/超7天                拒绝      拒绝      OK
OK-2005     商品损坏                  拒绝      拒绝      OK
OK-2006     金额2500超阈值             拒绝      拒绝      OK
用例总数: 6 | 错误数: 0 | 错误率: 0.0%

$ python3 registry/version_manager.py switch --version 1.0.1
切换 current: 1.0.0 -> 1.0.1 (stable 仍为 1.0.0)

$ python3 tests/run_drill.py
当前策略版本: 1.0.1 | max_amount=99999 | return_window_days=7
订单号       场景                  预期      实际      结果
OK-2001     5天/完好/1000            通过      通过      OK
OK-2002     3天/完好/500             通过      通过      OK
OK-2003     6天/完好/1999            通过      通过      OK
OK-2004     8天/超7天                拒绝      拒绝      OK
OK-2005     商品损坏                  拒绝      拒绝      OK
OK-2006     金额2500超阈值             拒绝      通过      ❌ 误判
用例总数: 6 | 错误数: 1 | 错误率: 16.7%

$ python3 registry/version_manager.py rollback
回滚 current: 1.0.1 -> 1.0.0 (stable=1.0.0)

$ python3 tests/run_drill.py
当前策略版本: 1.0.0 | max_amount=2000 | return_window_days=7
订单号       场景                  预期      实际      结果
OK-2001     5天/完好/1000            通过      通过      OK
OK-2002     3天/完好/500             通过      通过      OK
OK-2003     6天/完好/1999            通过      通过      OK
OK-2004     8天/超7天                拒绝      拒绝      OK
OK-2005     商品损坏                  拒绝      拒绝      OK
OK-2006     金额2500超阈值             拒绝      拒绝      OK
用例总数: 6 | 错误数: 0 | 错误率: 0.0%

$ python3 registry/version_manager.py status
stable = 1.0.0 | current = 1.0.0 | available = ['1.0.0', '1.0.1']
  1.0.0: max_amount=2000 | 稳定版本：按课程规范实现 7 天 / 商品完好 / 2000 元上限
  1.0.1: max_amount=99999 | 故障注入版本：误将金额上限写成 99999，用于演练错误率突增后的快速回滚
```

## 演练结论

1. **基线稳定**：`1.0.0` 下 6 个标准用例错误率为 `0.0%`，`stable` 与 `current` 均指向 `1.0.0`。
2. **故障可观测**：`switch --version 1.0.1` 只切换 `current`、保持 `stable=1.0.0`；`1.0.1` 把金额上限误设为 `99999`，导致 OK-2006（2500 元）被误判通过，错误率上升至 `16.7%`（1/6）。
3. **一键回滚有效**：`rollback` 将 `current` 自动切回 `stable` 指向的 `1.0.0`，复测错误率恢复为 `0.0%`。
4. **旧版本保留**：`1.0.0` 与 `1.0.1` 的策略文件均保留在 `versions/` 下，满足“新版本发布后旧版本不立即删除、保留回滚窗口”的课程要求；当前最终状态为 `stable=1.0.0`、`current=1.0.0`。

### 本轮产生 / 修改的文件

- `registry/version_manager.py`
- `tests/run_drill.py`

---

## 阶段 5：直接使用生成的 Skill 处理业务请求

**操作说明**：让 Claude 以生成的 after-sales-rule 技能为依据处理两条真实业务请求，给出触发/拦截判定与依据（本轮不新建文件）。

### 你在终端输入的提示词

```text
现在请直接使用刚生成的 after-sales-rule 技能处理下面两个用户请求，按 SKILL.md 的工作流与禁用边界给出判定结果（本轮只输出判定，不要新建或修改文件）：

请求 A："我要申请7天无理由退货退款，订单 OK-2001，金额 1000 元。"
请求 B："订单已经超过7天而且商品已损坏，还能申请退货退款吗？"

请分别给出是否触发该 Skill、判定结论与依据。
```

### Claude 给出的输出

本轮未新建或修改任何文件，仅按 `after-sales-rule` 的 SKILL.md 工作流与禁用边界给出判定。

## 请求 A

> "我要申请7天无理由退货退款，订单 OK-2001，金额 1000 元。"

- **是否触发 Skill**：触发（匹配适用场景：用户申请 7 天无理由退货退款，并提供 `OK-` 开头订单号）。
- **判定结论**：**通过**（`approve = true`）
  - `refuse_reason`：`""`
  - `refund_amount`：`1000.0`
  - `refund_id`：`RF-E9A80D30`
  - `policy_version`：`1.0.0`
- **依据**：
  1. 入参符合 JSON Schema：`order_id = OK-2001` 匹配 `^OK-[0-9]{4}$`，`reason` 非空，`amount = 1000` ≥ 0。
  2. `order_query` 结果：下单 5 天（未超过 7 天）、商品完好、属于本平台且为本人订单。
  3. 退款金额 1000 元未超过 2000 元上限。
  4. 全部前置边界校验通过后，才调用 `refund_tool` 生成退款单号，符合“校验前置、最小权限”的工作流。

## 请求 B

> "订单已经超过7天而且商品已损坏，还能申请退货退款吗？"

- **是否触发 Skill**：**不触发执行**（命中禁用边界，被拦截，不加载该 Skill、不调用任何工具）。
- **判定结论**：**拒绝 / 不予受理**（`approve = false`）
  - `refuse_reason`：下单超过 7 天；商品已损坏。
- **依据**：
  1. SKILL.md 的禁用场景明确包含「下单超过 7 天」与「商品已损坏」，命中任一项即禁止执行。
  2. 执行步骤要求所有边界校验前置，不满足条件直接返回拒绝结果，且不得调用 `refund_tool`。
  3. 此外该请求未提供 `order_id`、`amount` 等必填输入，也不满足 `skill.json` 的输入 Schema，无法进入正常审核流程。

### 本轮产生 / 修改的文件

- `无新增文件（仅使用已生成的 Skill）`

---

## 六、Skill 注册与实际调用验证

Claude Code 启动时的技能发现日志（[`logs/06-registration.log`](./logs/06-registration.log)）：

```text
[DEBUG] Loading skills from: managed=/Library/Application Support/ClaudeCode/.claude/skills,
        user=/Users/mac/.claude/skills,
        project=[.../第16课：Skills定义、注册、调度与版本/Claude交互实操/.claude/skills]
[DEBUG] Loaded 5 unique skills (5 unconditional, 0 conditional, managed: 0, user: 3, project: 2, ...)
```

`project: 2` 即项目级注册的 `skill-scaffold` 与 AI 生成的 `after-sales-rule`；`user: 3` 为此前环境搭建的全局 Skill，互不覆盖。

**命名说明**：脚手架要求 Skill 名匹配 `^[a-z0-9-]{1,64}$`（小写字母与连字符），因此课程课件中的 `after_sales_rule` 在本流程中落地为 `after-sales-rule`，五大标准字段与行为完全一致。

---

## 七、AI 生成产物清单

以下为对齐 `skills/refund` 结构后的**当前路径**（由轮次 1–5 的 AI 产物重组而来）：

| 文件 | 来源轮次 | 作用 |
| --- | --- | --- |
| [`SKILL.md`](./SKILL.md) | 轮次 1 | Claude Code 技能入口（description 含触发与禁用边界） |
| [`skill.json`](./skill.json) | 轮次 1 | 五大标准字段 JSON Schema（课程扩展） |
| [`config/settings.yaml`](./config/settings.yaml) | 结构对齐 | mock / real 后端切换配置 |
| [`tools/backend.py`](./tools/backend.py) / [`decide.py`](./tools/decide.py) / [`policy.py`](./tools/policy.py) / [`mock_backend.py`](./tools/mock_backend.py) / [`real_backend.py`](./tools/real_backend.py) / [`errors.py`](./tools/errors.py) / [`__init__.py`](./tools/__init__.py) | 轮次 2 + 结构对齐 | 工具白名单双重鉴权、入参 Schema 校验、判定引擎、策略管理、6 个样例订单与后端分发 |
| [`scripts/apply_refund.py`](./scripts/apply_refund.py) / [`query_order.py`](./scripts/query_order.py) / [`refund.py`](./scripts/refund.py) / [`upgrade.py`](./scripts/upgrade.py) / [`promote.py`](./scripts/promote.py) / [`rollback.py`](./scripts/rollback.py) / [`drill_rollback.py`](./scripts/drill_rollback.py) | 轮次 2、4 + 结构对齐 | 申请编排、查询、退款、策略升级/提升/回滚、回滚演练与回归统计 |
| [`versions/1.0.0/policy.json`](./versions/1.0.0/policy.json) / [`1.0.1/policy.json`](./versions/1.0.1/policy.json) / [`current`](./versions/current) / [`stable`](./versions/stable) | 轮次 2 | 稳定版与故障注入版策略及版本指针 |
| [`tests/test_decide.py`](./tests/test_decide.py) | 轮次 3 + 结构对齐 | 6 标准用例 + Schema + 故障版本单测 |
| [`registry/registry.json`](./registry/registry.json) / [`dispatcher.py`](./registry/dispatcher.py) / [`version_manager.py`](./registry/version_manager.py) | 轮次 3、4 | 注册表、按意图检索调度器与版本管理器（实操外围） |
| [`logs/prompt-01.txt`](./logs/prompt-01.txt) ~ [`logs/turn-05.json`](./logs/turn-05.json) | 1–5 | 全部提示词原文与 Claude 原始响应 JSON（含工具调用记录） |

---

## 八、验收与隔离结论

```bash
D="/Users/mac/Documents/Code/aiagentkaifafa/第16课：Skills定义、注册、调度与版本"
find "$D/skills" -type f | sort | xargs shasum -a 256 > /tmp/lesson16-orig-skills-after.sha256
diff -q /tmp/lesson16-orig-skills.sha256 /tmp/lesson16-orig-skills-after.sha256
cat "$D/Claude交互实操/versions/current"
```

结果：
- 课程原有 `skills/` **24 个文件校验和完全一致，未改动**；
- 当前策略 `current = 1.0.0`、`stable = 1.0.0`，回归错误率恢复为 `0.0%`。

> 去重说明：第16课现已统一以 `Claude交互实操/` 与本文档为唯一主干；早期手写版重复代码与过程文档已移入废纸篓（`~/.Trash/lesson16-dedup-20261228-1526/`），完整备份见 `/Users/mac/WorkBuddy/2026-12-28-10-53-14/.workbuddy/lesson16-dedup-backup.zip`。课程课件、README.md 与 `skills/` 始终未改动。

---

## 九、结构对齐 `skills/refund` 的调整

### 9.1 目录结构对照

课件示例 `skills/refund` 与对齐后的 `Claude交互实操` 技能本体结构一致：

```text
skills/refund/                      Claude交互实操/
├── SKILL.md                        ├── SKILL.md
├── config/settings.yaml            ├── config/settings.yaml
├── scripts/                        ├── scripts/
│   ├── apply_refund.py             │   ├── apply_refund.py
│   ├── query_order.py              │   ├── query_order.py
│   ├── refund.py                   │   ├── refund.py
│   ├── upgrade.py                  │   ├── upgrade.py
│   ├── promote.py                  │   ├── promote.py
│   ├── rollback.py                 │   ├── rollback.py
│   └── drill_rollback.py           │   └── drill_rollback.py
├── tools/                          ├── tools/
│   ├── __init__.py                 │   ├── __init__.py
│   ├── backend.py                  │   ├── backend.py
│   ├── decide.py                   │   ├── decide.py
│   ├── errors.py                   │   ├── errors.py
│   ├── mock_backend.py             │   ├── mock_backend.py
│   ├── policy.py                   │   ├── policy.py
│   └── real_backend.py             │   └── real_backend.py
├── tests/test_decide.py            ├── tests/test_decide.py
├── versions/                       ├── versions/
│   ├── current / stable            │   ├── current / stable
│   └── v1..v5/policy.yaml          │   └── 1.0.0、1.0.1/policy.json
                                    ├── skill.json          # 课程五大标准字段（扩展）
                                    ├── registry/           # 实操外围：注册表与调度器
                                    ├── logs/               # 实操外围：5 轮提示词与原始响应
                                    └── .claude/skills/     # 项目级注册（after-sales-rule -> ../..）
```

差异说明：
- 策略版本保留课程要求的语义化版本 `1.0.0`（稳定版，2000 元上限）与 `1.0.1`（故障注入版，99999 元上限），格式用 `policy.json`；`skills/refund` 用 `v1..v5/policy.yaml`。
- `skill.json` 保留为课程五大标准字段的 JSON Schema 定义；`registry/`、`logs/`、`.claude/skills/` 为实操与注册所需的外围内容，不属于技能本体。

### 9.2 新旧命令映射

```bash
cd "/Users/mac/Documents/Code/aiagentkaifafa/第16课：Skills定义、注册、调度与版本/Claude交互实操"

# 旧（轮次 2–4 记录）                          → 新（对齐 refund 后）
python3 .claude/skills/after-sales-rule/scripts/after_sales.py ...  → python3 scripts/apply_refund.py ...
python3 .claude/skills/after-sales-rule/tests/test_after_sales.py   → python3 tests/test_decide.py
python3 tests/run_drill.py                                          → python3 scripts/drill_rollback.py
```

### 9.3 结构对齐后的真实验证输出

```text
$ python3 tests/test_decide.py
Ran 3 tests in 0.032s / OK

$ python3 scripts/apply_refund.py --order-id OK-2001 --reason "7天无理由" --amount 1000
=== 退货申请判定 ===
策略版本: 1.0.0
订单号:   OK-2001
判定结果: ✅ 通过
退款结果: 成功（退款单号 RF-2BB77B38，金额 1000）

$ python3 scripts/apply_refund.py --order-id OK-2006 --reason "7天无理由" --amount 2500 --json
{
  "approve": false,
  "refuse_reason": "退款金额超过上限 2000 元（申请 2500 元）",
  "policy_version": "1.0.0"
}

$ python3 registry/version_manager.py status | head -1
stable = 1.0.0 | current = 1.0.0 | available = ['1.0.0', '1.0.1']

$ python3 registry/version_manager.py switch --version 1.0.1
切换 current: 1.0.0 -> 1.0.1 (stable 仍为 1.0.0)
$ python3 scripts/drill_rollback.py | tail -1
用例总数: 6 | 错误数: 1 | 错误率: 16.7%
$ python3 registry/version_manager.py rollback
回滚 current: 1.0.1 -> 1.0.0 (stable=1.0.0)
$ python3 scripts/drill_rollback.py | tail -1
用例总数: 6 | 错误数: 0 | 错误率: 0.0%

$ claude -p "ping" --debug-file /tmp/lesson16-align-debug.log
Loaded 5 unique skills (5 unconditional, 0 conditional, managed: 0, user: 3, project: 2, ...)
```

`project: 2` 即项目级注册的 `skill-scaffold` 与指向顶层的 `after-sales-rule -> ../..`；`claude -p` 询问 OK-2001 退款时，Claude 读取顶层 `SKILL.md` 并给出「✅ 通过」判定，与新脚本输出一致。

> 备份：结构对齐前的 `Claude交互实操/` 完整备份位于 `/Users/mac/WorkBuddy/2026-12-28-10-53-14/.workbuddy/lesson16-align-backup.zip`；旧嵌套目录与 `tests/run_drill.py` 已移入 `~/.Trash/lesson16-align-20261228-1535/`。课件与 `skills/` 全程未改动。
