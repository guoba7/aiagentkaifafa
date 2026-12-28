# 第16课课后实践作业｜「优惠券发放」Skill Claude Code 交互执行流程文档

> 执行日期：2026-12-28
> 作业依据：课件 [`第16课 Skills定义注册调度与版本.pdf`](../../第16课%20Skills定义注册调度与版本.pdf) P07–P11（五大标准字段）、P13–P15（按意图加载 / 权限边界 / 版本回滚）、P18–P20（实操三步）、P21（课后实践作业）
> 课程目录：`/Users/mac/Documents/Code/aiagentkaifafa/第16课：Skills定义、注册、调度与版本`
> 作业目录：`./`（即 `Claude交互实操/coupon-issue/`，与同级 `after-sales-rule/`、`../skills/` 与课件 PDF 完全隔离）
> 路径说明：下文「提示词原文」与「Claude 给出的输出」为会话历史原文，保留了执行当时的目录名 `课后实践作业_优惠券发放Skill/Claude交互实操`；当前已按两个 Skill 的结构归并到 `Claude交互实操/coupon-issue/`（售后 Skill 在 `Claude交互实操/after-sales-rule/`），文件链接均指向当前位置。
> 会话 ID：`bd002929-b3c7-4692-8784-a8c18634f27a`（同一会话连续 5 轮，可用 `claude --resume bd002929-b3c7-4692-8784-a8c18634f27a` 继续）
> 模型：Claude Code `2.1.358` + DeepSeek V4.1 Flash（`deepseek-flash[1m]`）
>
> 逐字原文：[5轮Claude交互提示词与输出原文.md](./5轮Claude交互提示词与输出原文.md)；同目录下第16课售后 Skill 实操：[after-sales-rule/第16课Claude交互执行流程文档.md](../after-sales-rule/第16课Claude交互执行流程文档.md)。
>
> 本文档按**真实终端会话回放**整理：从打开终端、进入目录、运行脚手架、启动 `claude`，到逐轮输入作业提示词、Claude 调用脚手架生成 Skill、再用生成的 Skill 完成测试、调度、版本回滚与业务请求验证；所有提示词与输出均为会话原文，来自 [`Claude交互实操/logs/prompt-01.txt`](./logs/prompt-01.txt) ~ [`turn-05.json`](./logs/turn-05.json)。

---

## 一、打开终端并启动 Claude Code

**步骤 1｜打开终端，进入指定作业目录**

```bash
cd "/Users/mac/Documents/Code/aiagentkaifafa/第16课：Skills定义、注册、调度与版本/Claude交互实操/coupon-issue"
```

**步骤 2｜准备脚手架技能（项目级注册，仅在当前作业目录生效）**

```bash
mkdir -p .claude/skills logs config scripts tools tests registry versions data
ln -sfn /Users/mac/WorkBuddy/2026-12-28-10-53-14/ai-dev-env/skills/skill-scaffold .claude/skills/skill-scaffold
python3 .claude/skills/skill-scaffold/scripts/scaffold_skill.py coupon-issue --target .claude/skills
```

终端输出：

```text
✅ 已生成: /Users/mac/Documents/Code/aiagentkaifafa/第16课：Skills定义、注册、调度与版本/课后实践作业_优惠券发放Skill/Claude交互实操/.claude/skills/coupon-issue
   入口: /Users/mac/Documents/Code/aiagentkaifafa/第16课：Skills定义、注册、调度与版本/课后实践作业_优惠券发放Skill/Claude交互实操/.claude/skills/coupon-issue/SKILL.md
   ⚠️  请编辑 SKILL.md，把 description 和执行步骤替换为真实内容
```

**步骤 3｜启动 Claude Code**

```bash
claude
```

进入交互会话后，依次输入下面 5 条提示词。为完整捕获终端里的提示词与 AI 输出，本次以同一会话逐轮执行（等价交互输入 `claude -p "<提示词>" --resume <会话ID> --dangerously-skip-permissions --output-format json`），日志文件在 [`Claude交互实操/logs/`](./logs/) 下。

### 会话总览

| 轮次 | 对应课件/作业要求 | 你输入的提示词要点 | Claude 产出 |
| --- | --- | --- | --- |
| 1 | P07–P11、P18 五大标准字段 | 补全脚手架生成的 `coupon-issue`，严格定义输入/输出/适用/禁用/所需工具 | [`SKILL.md`](./.claude/skills/coupon-issue/SKILL.md)、[`skill.json`](./.claude/skills/coupon-issue/skill.json) |
| 2 | P19 执行逻辑与边界校验 | 实现新用户限定、最低消费、库存检查、重复领取拦截 + 工具层与 CLI | [`tools/`](./tools/)、[`scripts/`](./scripts/)、[`versions/`](./versions/)、[`config/settings.yaml`](./config/settings.yaml) |
| 3 | P20 测试验证 + 作业用例要求 | 设计 ≥3 正常 + ≥3 异常用例并运行 | [`tests/test_decide.py`](./tests/test_decide.py)（11 业务用例 + 8 个 unittest 全部通过） |
| 4 | P13–P15、P20 注册与回滚 | 注册、按意图调度、工具白名单校验、语义化版本与回滚演练 | [`registry/`](./registry/)、[`scripts/drill_rollback.py`](./scripts/drill_rollback.py) |
| 5 | 使用生成的 Skill | 用生成的 Skill 处理 4 条真实业务请求并给出判定 | 仅输出判定与规则命中，不改任何代码/文档 |

---

## 阶段 1：用脚手架定义五大标准字段（课件 P07–P11、P18）

**操作说明**：在 Claude Code 会话中输入第 1 条提示词，要求把 `skill-scaffold` 生成的骨架补全为「优惠券发放」Skill 的元数据，用 JSON Schema 严格定义五个标准字段。

### 你在终端输入的提示词

```text
请按第16课课件 P07-P11、P18 的「五大标准字段」规范，完成课后实践作业第 1 步：把已由 skill-scaffold 生成的 .claude/skills/coupon-issue 骨架补全为「优惠券发放」Skill 的元数据定义。

约束：只在当前目录（课后实践作业_优惠券发放Skill/Claude交互实操）内操作；不要修改上一级目录中的课件 PDF、skills/ 和 Claude交互实操/ 内容。

具体要求：
1. 编辑 .claude/skills/coupon-issue/SKILL.md：frontmatter 的 name 为 coupon-issue，description 必须写清触发条件与禁用边界（不超过 1024 字符）；正文包含五大标准字段表、执行流程、工具权限边界。
2. 在 .claude/skills/coupon-issue/ 下创建 skill.json，用 JSON Schema 严格定义五大标准字段：
   - 输入 input：user_id（string 必填，pattern ^U-[0-9]{4}$）、coupon_id（string 必填，pattern ^CP-[0-9]{4}$）、order_amount（number 必填，minimum 0，当前消费金额）；可选 channel（enum app/web/mini_program）；additionalProperties false。
   - 输出 output：approve（boolean 必填）、refuse_reason（string 必填，通过时为空字符串）；可选 coupon_code、discount_amount、policy_version；additionalProperties false。
   - 适用场景 apply_when：用户在本平台主动领取优惠券、下单达到门槛时自动发券，或运营活动向符合条件的新用户发券时。
   - 禁用场景 forbid_when：非新用户（已有历史订单）、消费金额低于最低消费门槛、优惠券库存为 0、该用户已领取过同券（重复领取）、非本平台/非本人用户、代他人领券或拆单绕过门槛。
   - 所需工具 tools：仅 ["user_query", "coupon_query", "coupon_issue_tool"]，遵循最小权限原则。
   - policy 常量：new_user_only true、max_historical_orders 0、min_spend_required true、stock_check_required true、duplicate_claim_block true。
3. 校验 skill.json 可被 JSON 解析、SKILL.md frontmatter 合法，并列出生成/修改的文件路径，简述五大字段含义。
```

### Claude 给出的输出

课后实践作业第 1 步已完成：所有改动都只在 `Claude交互实操/` 目录内进行，没有触碰它上一级的课件 PDF、`skills/` 和 `Claude交互实操/` 内容。

## 生成或修改的文件

- `.claude/skills/coupon-issue/SKILL.md`：已补全 frontmatter 和正文。
- `.claude/skills/coupon-issue/skill.json`：新建了该文件，用 JSON Schema 定义五大标准字段。

这两个文件的完整路径分别是：
`/Users/mac/Documents/Code/aiagentkaifafa/第16课：Skills定义、注册、调度与版本/课后实践作业_优惠券发放Skill/Claude交互实操/.claude/skills/coupon-issue/SKILL.md`
`/Users/mac/Documents/Code/aiagentkaifafa/第16课：Skills定义、注册、调度与版本/课后实践作业_优惠券发放Skill/Claude交互实操/.claude/skills/coupon-issue/skill.json`

## 五大标准字段含义

1. **输入（`input`）**：用 JSON Schema 严格定义入参。`user_id` 为必填 string，匹配 `^U-[0-9]{4}$`；`coupon_id` 为必填 string，匹配 `^CP-[0-9]{4}$`；`order_amount` 为必填 number，`minimum: 0`，表示当前消费金额；`channel` 可选，取值为 `app/web/mini_program`；`additionalProperties: false` 拒绝多余字段。
2. **输出（`output`）**：必填 `approve`（boolean）和 `refuse_reason`（string，通过时为空字符串）；可选 `coupon_code`、`discount_amount`、`policy_version`；同样禁止额外字段。
3. **适用场景（`apply_when`）**：用户在本平台主动领取优惠券、下单达到门槛时自动发券，或运营活动向符合条件的新用户发券时。
4. **禁用场景（`forbid_when`）**：非新用户（已有历史订单）、消费金额低于最低消费门槛、优惠券库存为 0、该用户已领取过同券（重复领取）、非本平台/非本人用户、代他人领券或拆单绕过门槛。
5. **所需工具（`tools`）**：仅 `["user_query", "coupon_query", "coupon_issue_tool"]`，遵循最小权限原则；未声明的工具无法调用。

此外，`skill.json` 还定义了 `policy` 常量（`new_user_only: true`、`max_historical_orders: 0`、`min_spend_required: true`、`stock_check_required: true`、`duplicate_claim_block: true`），`SKILL.md` 正文包含五大标准字段表、判定规则、7 步执行流程与工具权限边界。

## 校验结果

- `skill.json` 可被 JSON 正常解析；脚本已逐项核对必填项、正则、枚举、`minimum`、`additionalProperties: false`、工具白名单和 `policy` 常量，结果全部符合要求。
- 当前环境未安装 `jsonschema` 模块，因此没有执行 JSON Schema Draft 7 的自动结构校验；所用关键字均为标准 JSON Schema 关键字。
- `SKILL.md` 的 frontmatter 可被 YAML 正常解析，`name: coupon-issue` 与目录名一致，`description` 长度为 200 字符（≤1024），并覆盖触发条件与全部禁用边界。

### 本轮产生 / 修改的文件

- [`Claude交互实操/.claude/skills/coupon-issue/SKILL.md`](./.claude/skills/coupon-issue/SKILL.md)
- [`Claude交互实操/.claude/skills/coupon-issue/skill.json`](./.claude/skills/coupon-issue/skill.json)

---

## 阶段 2：编写边界校验与工具层（课件 P19）

**操作说明**：输入第 2 条提示词，要求按课件示例 `skills/refund` 的结构把技能本体对齐到顶层，并实现四项前置边界校验、系统工具白名单双重鉴权、持久化领取账本与命令行入口。

### 你在终端输入的提示词

```text
请按第16课课件 P19「编写 Skill 执行逻辑与边界校验」完成课后实践作业第 2 步：实现「优惠券发放」Skill 的工具层与边界校验逻辑，并把技能本体按课件示例 skills/refund 的结构对齐到当前 Claude交互实操/ 顶层。

约束：只在当前目录内操作；不改课件 PDF、上一级的 skills/ 与 Claude交互实操/；零第三方依赖（仅 Python 标准库）。

具体要求：
1. 结构对齐：把 .claude/skills/coupon-issue/SKILL.md 与 skill.json 同步到当前目录顶层（SKILL.md、skill.json），保留 .claude/skills/coupon-issue 作为 Claude Code 项目级注册入口并保持内容一致。
2. config/settings.yaml：配置 backend.type: mock（可选 real），mock.ledger_file: data/claims.json。
3. tools/ 目录（与 skills/refund 同构）：
   - errors.py：UserNotFoundError、CouponNotFoundError、ToolPermissionError、IssueError。
   - backend.py：SYSTEM_TOOL_WHITELIST = frozenset({"user_query", "coupon_query", "coupon_issue_tool"})；零依赖读取 settings.yaml；authorize(tool_name, declared_tools) 实现「系统白名单 + Skill 声明清单」双重鉴权；get_backend(declared_tools=None, ledger_file=None) 分发 mock/real。
   - mock_backend.py：内置样例用户与优惠券；实现 query_user(user_id)、query_coupon(coupon_id)、issue_coupon(user_id, coupon_id, discount_amount) 三个原子能力；发放成功时把领取记录与库存扣减持久化到账本 JSON 文件（默认 data/claims.json，支持 ledger_file 覆盖），使跨进程重复领取也能被拦截；提供 reset_ledger() 便于测试与演练复位。
     样例用户：U-1001/U-1002/U-1003 为新用户（platform=our_platform、owner=self、order_count=0）；U-1004 为老用户（order_count=5）；U-1005 为新用户但已领取过 CP-2001。
     样例优惠券：CP-2001（min_spend=100，discount_amount=20，stock=100）；CP-2002（min_spend=200，discount_amount=50，stock=3）；CP-2003（min_spend=50，discount_amount=10，stock=0）。
   - real_backend.py：对接真实用户/优惠券/发券 HTTP API 的骨架，鉴权 token 走环境变量。
   - policy.py：读取 versions/current、versions/stable 与 versions/<version>/policy.json；提供 load_policy_doc、load_policy、load_skill_spec、list_versions、next_version。
   - decide.py：validate_input(payload, schema) 按 skill.json 的 input Schema 校验（required、type、pattern、enum、minimum、additionalProperties:false）；纯函数 decide(user, coupon, order_amount, policy, claimed) 汇总全部拒绝原因，覆盖四项边界校验（新用户限定 new_user_only/max_historical_orders、最低消费 order_amount >= min_spend、库存检查 stock > 0、重复领取拦截 coupon_id not in claimed）及本平台/本人归属校验；高层编排 check_issue(user_id, coupon_id, order_amount, channel=None, policy_version=None, ledger_file=None) 执行「入参校验 → 读策略 → 查用户 → 查券与领取记录 → 前置判定 → 全部通过才调用 coupon_issue_tool」，返回符合 output Schema 的 dict（approve、refuse_reason、可选 coupon_code、discount_amount、policy_version）。
4. versions/1.0.0/policy.json（初始稳定策略，含上述四项开关与阈值）、versions/1.0.1/policy.json（故障注入版：duplicate_claim_block=false，用于后续回滚演练）、versions/current 与 versions/stable 均指向 1.0.0。
5. scripts/：issue_coupon.py（命令行入口，参数 --user-id、--coupon-id、--order-amount、--channel、--policy-version、--ledger、--json，输出人类可读或 JSON）、query_user.py、query_coupon.py、reset_ledger.py（清空账本恢复库存）。
6. 完成后实际执行 3 条命令验证：一条正常发券、一条低于最低消费被拒、一条重复领取被拒，并贴出真实输出。
```

### Claude 给出的输出

第 2 步已完成。所有文件都只在当前 `Claude交互实操/` 目录内生成或修改，并且只使用 Python 标准库。

## 生成或修改的文件

| 路径 | 说明 |
| --- | --- |
| `SKILL.md`、`skill.json` | 已从 `.claude/skills/coupon-issue/` 同步到顶层；与 `.claude` 下的副本逐字节一致（`cmp` 校验通过） |
| `.claude/skills/coupon-issue/SKILL.md`、`skill.json` | 保留为 Claude Code 项目级注册入口；其中 SKILL.md 补充了目录结构、执行流程与命令速查 |
| `config/settings.yaml` | `backend.type: mock`，`mock.ledger_file: data/claims.json`，以及 `real` 后端配置（token 环境变量 `COUPON_API_TOKEN`） |
| `tools/errors.py` | `UserNotFoundError`、`CouponNotFoundError`、`ToolPermissionError`、`IssueError` |
| `tools/backend.py` | `SYSTEM_TOOL_WHITELIST`、不依赖第三方库的 `load_settings()`、`authorize()` 执行白名单与 Skill 声明清单的双重鉴权、`get_backend(declared_tools=None, ledger_file=None)` |
| `tools/mock_backend.py` | 样例用户 U-1001~U-1005 与优惠券 CP-2001~CP-2003；`query_user`、`query_coupon`、`issue_coupon` 三个原子操作；把领取记录和库存扣减写入账本 JSON（原子写入，`ledger_file` 可覆盖），并提供 `reset_ledger()` |
| `tools/real_backend.py` | 通过 HTTP JSON 调用用户查询、优惠券查询和发券 API 的后端骨架，token 从环境变量读取 |
| `tools/policy.py` | `load_policy_doc`、`load_policy`、`load_skill_spec`、`list_versions`、`next_version` 及版本指针读写 |
| `tools/decide.py` | `validate_input` 按 `skill.json` 的 input Schema 校验；`decide` 是纯函数判定，汇总全部拒绝原因；`check_issue` 负责高层编排 |
| `versions/1.0.0/policy.json` | 初始稳定策略（`duplicate_claim_block: true`） |
| `versions/1.0.1/policy.json` | 故障注入版（`duplicate_claim_block: false`） |
| `versions/current`、`versions/stable` | 均指向 `1.0.0` |
| `scripts/issue_coupon.py`、`query_user.py`、`query_coupon.py`、`reset_ledger.py` | 命令行入口，支持 `--json`；`issue_coupon.py` 支持 `--user-id`、`--coupon-id`、`--order-amount`、`--channel`、`--policy-version`、`--ledger`、`--json` |
| `data/claims.json` | 验证后由 `reset_ledger.py` 生成的账本，已清空领取记录，并恢复初始库存 |

## 3 条验证命令与真实输出

先执行 `python3 scripts/reset_ledger.py` 初始化账本，然后依次执行：

**1) 正常发券**：`python3 scripts/issue_coupon.py --user-id U-1001 --coupon-id CP-2001 --order-amount 150 --json`
```json
{
  "approve": true,
  "refuse_reason": "",
  "policy_version": "1.0.0",
  "coupon_code": "CC-6FC431CC",
  "discount_amount": 20.0
}
```

**2) 低于最低消费被拒**：`python3 scripts/issue_coupon.py --user-id U-1002 --coupon-id CP-2001 --order-amount 50 --json`
```json
{
  "approve": false,
  "refuse_reason": "消费金额 50 低于最低消费门槛 100 元",
  "policy_version": "1.0.0"
}
```

**3) 重复领取被拒（跨进程读取账本）**：`python3 scripts/issue_coupon.py --user-id U-1001 --coupon-id CP-2001 --order-amount 150 --json`
```json
{
  "approve": false,
  "refuse_reason": "用户已领取过同券 CP-2001（重复领取）",
  "policy_version": "1.0.0"
}
```

账本在首次发券后已记录领取记录，并把 `CP-2001` 库存扣减到 99（通过 `query_coupon.py` 验证）。验证完成后已执行 `python3 scripts/reset_ledger.py` 复位，库存恢复为 `CP-2001=100, CP-2002=3, CP-2003=0`，使后续步骤从干净状态开始。

## 附加自检

- 入参 Schema 校验覆盖 required、type、pattern、enum、minimum 与 `additionalProperties: false`。
- 双重鉴权：未在 Skill 声明清单中的工具、以及不在系统白名单中的工具，都会抛出 `ToolPermissionError`。
- 边界场景：U-1004（老用户）、CP-2003（库存 0）、U-1005（已领取 CP-2001）、不存在的用户或优惠券、非法入参，均按预期拒绝；多个不满足项会一次性汇总返回。
- 输出字段与 `skill.json` 的 `output` Schema 一致；`1.0.1` 故障策略下 `duplicate_claim_block` 关闭（重复领取放行），可用于下一轮回滚演练。

### 本轮产生 / 修改的文件

[`config/settings.yaml`](./config/settings.yaml)、[`data/claims.json`](./data/claims.json)、[`skill.json`](./skill.json)、[`SKILL.md`](./SKILL.md)、[`tools/`](./tools/)（7 个文件）、[`scripts/`](./scripts/)（4 个文件）、[`versions/`](./versions/)

---

## 阶段 3：设计测试用例并验证正确性（课件 P20 前半 / 作业用例要求）

**操作说明**：输入第 3 条提示词，要求至少覆盖 3 个正常场景与 3 个异常场景，并做契约断言、权限校验与故障版本校验。

### 你在终端输入的提示词

```text
请按第16课课件 P20「测试验证」与课后实践作业要求，完成第 3 步：设计并实现「优惠券发放」Skill 的测试用例，至少覆盖 3 个正常场景和 3 个异常场景，并运行验证正确性。

约束：只在当前目录内操作；不改课件 PDF、上一级的 skills/ 与 Claude交互实操/；测试必须可重复运行，不能污染 data/claims.json（每个用例使用临时账本文件隔离）。

具体要求：
1. 创建 tests/test_decide.py（unittest），用清晰的用例表覆盖以下场景（可增加）：
   正常场景（≥3）：
   - TC-01 U-1001 + CP-2001 + 150 元：新用户满 100 减 20 → 通过，discount_amount=20
   - TC-02 U-1002 + CP-2002 + 200 元：恰好等于最低消费 200 的边界值 → 通过，discount_amount=50
   - TC-03 U-1003 + CP-2001 + 999 元：高消费金额 → 通过
   - TC-04 U-1001 + CP-2002 + 300 元：同一新用户领取不同券 → 通过（重复领取只拦截同券）
   异常场景（≥3）：
   - TC-05 U-1004（历史订单 5 笔老用户）+ CP-2001 + 150 元 → 拒绝：非新用户
   - TC-06 U-1001 + CP-2001 + 99 元（低于 100 门槛） → 拒绝：低于最低消费
   - TC-07 U-1001 + CP-2003（库存 0）+ 100 元 → 拒绝：库存为 0
   - TC-08 U-1005（预置已领 CP-2001）+ CP-2001 + 150 元 → 拒绝：重复领取
   - TC-09 U-1001 连续两次领取 CP-2001 → 第二次拒绝：重复领取（验证持久化账本跨调用拦截）
   - TC-10 非法入参（user_id 格式错误、order_amount 为负、channel 非法、多余字段）→ 拒绝
   - TC-11 不存在的用户/优惠券 → 拒绝
   每个用例都要断言 approve、refuse_reason、policy_version、以及通过时存在 coupon_code/discount_amount、拒绝时不存在 coupon_code。
2. 增加工具权限与版本故障用例：
   - 校验 authorize() 对白名单外工具与未在 Skill 声明的工具均抛 ToolPermissionError；
   - 校验 1.0.1 故障策略（duplicate_claim_block=false）会让 U-1005 领取 CP-2001 误通过，而 1.0.0 稳定版拒绝，为下一轮回滚演练提供依据。
3. 实际运行 python3 -m unittest discover -s tests -v，贴出真实输出与通过数。
4. 额外用命令行脚本真实演示至少 1 条正常与 1 条异常（使用 --ledger 指向临时账本，结束后复位 data/claims.json），贴出真实命令与输出。
```

### Claude 给出的输出

第 3 步已完成。本次改动只发生在当前目录：新增 `tests/test_decide.py`，并微调 `tools/decide.py`，使入参校验失败的结果也带上 `policy_version`，满足每个用例都要断言该字段的要求。

## 测试设计与覆盖

`tests/test_decide.py` 使用 `unittest`，在内置的 `CASE_TABLE` 用例表中为每个用例分配独立的临时账本 `tempfile.TemporaryDirectory()/TC-xx.json`；并在 `setUpClass` 和 `tearDownClass` 中对比 `data/claims.json` 的字节内容，确保测试不会污染默认账本。

- **正常场景**：TC-01 是 U-1001 用 CP-2001 消费 150 元，通过且优惠 20 元；TC-02 是 U-1002 用 CP-2002 消费 200 元，恰好等于最低消费 200 元的边界值，通过且优惠 50 元；TC-03 是 U-1003 用 CP-2001 消费 999 元并通过，同时带合法渠道 app；TC-04 是 U-1001 用 CP-2002 消费 300 元，通过，因为重复领取只拦截同一张券。
- **异常场景**：TC-05 为老用户 U-1004，拒绝原因为非新用户；TC-06 消费 99 元，拒绝原因为低于最低消费；TC-07 用库存为 0 的 CP-2003，拒绝原因为库存为 0；TC-08 为预置已领取 CP-2001 的 U-1005，拒绝原因为重复领取；TC-09 中 U-1001 连续两次领取同一张券，第二次被持久化账本拦截；TC-10 覆盖 `user_id` 格式错误、`order_amount` 为负、`channel` 非法和多余字段，均由 Schema 拒绝；TC-11 覆盖不存在的用户或优惠券，予以拒绝。
- **契约断言**：每个用例都断言 `approve`、`refuse_reason`、`policy_version`；通过时断言存在 `coupon_code` 与 `discount_amount` 且优惠金额正确，拒绝时断言不存在 `coupon_code`、`discount_amount`，并检查输出不含 Schema 之外字段。
- **权限与版本**：校验 `authorize()` 对白名单外工具、未在 Skill 声明清单中的工具均抛 `ToolPermissionError`；并校验在 1.0.1 故障策略（`duplicate_claim_block=false`）下 U-1005 领取 CP-2001 会被错误放行，而 1.0.0 稳定版拒绝，且回滚到 1.0.0 后同一账本再次拒绝。
- **附加**：纯函数 `decide` 一次汇总 6 条拒绝原因；`reset_ledger` 恢复库存与领取记录。

## 实际运行输出

命令：`python3 -m unittest discover -s tests -v`

```text
test_authorize_requires_whitelist_and_declaration (test_decide.TestCouponIssue.test_authorize_requires_whitelist_and_declaration)
工具权限：白名单外工具与未在 Skill 声明的工具均抛 ToolPermissionError。 ... ok
test_case_table (test_decide.TestCouponIssue.test_case_table)
TC-01 ~ TC-08：正常与异常用例表，每个用例独立临时账本。 ... ok
test_decide_collects_all_reasons (test_decide.TestCouponIssue.test_decide_collects_all_reasons)
纯函数 decide：一次汇总归属、新用户、门槛、库存、重复领取全部原因。 ... ok
test_faulty_policy_version_1001 (test_decide.TestCouponIssue.test_faulty_policy_version_1001)
版本故障：1.0.1（duplicate_claim_block=false）误放行 U-1005 重复领取。 ... ok
test_reset_ledger_restores_stock_and_claims (test_decide.TestCouponIssue.test_reset_ledger_restores_stock_and_claims)
reset_ledger：清空临时账本领取记录并恢复库存。 ... ok
test_tc09_duplicate_claim_persisted_across_calls (test_decide.TestCouponIssue.test_tc09_duplicate_claim_persisted_across_calls)
TC-09：U-1001 连续两次领取 CP-2001，第二次被持久化账本拦截。 ... ok
test_tc10_invalid_input_rejected (test_decide.TestCouponIssue.test_tc10_invalid_input_rejected)
TC-10：非法入参（格式、负数、非法渠道、多余字段）→ 拒绝且不调用工具。 ... ok
test_tc11_user_or_coupon_not_found (test_decide.TestCouponIssue.test_tc11_user_or_coupon_not_found)
TC-11：不存在的用户/优惠券 → 拒绝。 ... ok

----------------------------------------------------------------------
Ran 8 tests in 0.252s

OK
```

## 命令行真实演示（临时账本）

临时账本：`/tmp/coupon-issue-demo-1798444254.json`

```text
$ python3 scripts/issue_coupon.py --user-id U-1001 --coupon-id CP-2001 --order-amount 150 --ledger /tmp/coupon-issue-demo-1798444254.json --json
{
  "approve": true,
  "refuse_reason": "",
  "policy_version": "1.0.0",
  "coupon_code": "CC-9484681A",
  "discount_amount": 20.0
}

$ python3 scripts/issue_coupon.py --user-id U-1002 --coupon-id CP-2001 --order-amount 50 --ledger /tmp/coupon-issue-demo-1798444254.json --json
{
  "approve": false,
  "refuse_reason": "消费金额 50 低于最低消费门槛 100 元",
  "policy_version": "1.0.0"
}

$ python3 scripts/issue_coupon.py --user-id U-1001 --coupon-id CP-2001 --order-amount 150 --ledger /tmp/coupon-issue-demo-1798444254.json --json
{
  "approve": false,
  "refuse_reason": "用户已领取过同券 CP-2001（重复领取）",
  "policy_version": "1.0.0"
}
```

临时账本随后已删除，并执行 `python3 scripts/reset_ledger.py` 复位 `data/claims.json`：

```text
✅ 账本已重置：.../data/claims.json
领取记录已清空，库存已恢复：CP-2001=100, CP-2002=3, CP-2003=0
```

当前 `data/claims.json` 为 `{"claims": [], "stock": {"CP-2001": 100, "CP-2002": 3, "CP-2003": 0}}`，处于干净初始状态。

### 用例清单速查（4 正常 + 7 异常，超过作业要求的 3 + 3）

| 用例 | 类型 | 输入（用户 / 券 / 消费额） | 预期 | 命中规则 |
| --- | --- | --- | --- | --- |
| TC-01 | 正常 | U-1001 / CP-2001 / 150 | 通过，优惠 20 | 新用户 + 满 100 + 有库存 + 未领过 |
| TC-02 | 正常 | U-1002 / CP-2002 / 200 | 通过，优惠 50 | 恰好等于 200 门槛边界值 |
| TC-03 | 正常 | U-1003 / CP-2001 / 999 | 通过，优惠 20 | 高消费金额、`channel=app` 合法 |
| TC-04 | 正常 | U-1001 / CP-2002 / 300 | 通过，优惠 50 | 同用户领不同券，不触发重复拦截 |
| TC-05 | 异常 | U-1004（5 笔历史订单）/ CP-2001 / 150 | 拒绝 | 新用户限定 |
| TC-06 | 异常 | U-1001 / CP-2001 / 99 | 拒绝 | 最低消费门槛 |
| TC-07 | 异常 | U-1001 / CP-2003（stock=0）/ 100 | 拒绝 | 库存检查 |
| TC-08 | 异常 | U-1005（已领 CP-2001）/ CP-2001 / 150 | 拒绝 | 重复领取拦截 |
| TC-09 | 异常 | U-1001 连续两次领 CP-2001 | 第二次拒绝 | 持久化账本重复领取拦截 |
| TC-10 | 异常 | 非法 ID / 负金额 / 非法渠道 / 多余字段 | 拒绝 | 输入 JSON Schema |
| TC-11 | 异常 | 不存在的用户或优惠券 | 拒绝 | 归属与本平台数据校验 |

### 本轮产生 / 修改的文件

[`tests/test_decide.py`](./tests/test_decide.py)、[`tools/decide.py`](./tools/decide.py)（入参校验失败时补齐 `policy_version`）

---

## 阶段 4：注册、按意图调度与版本回滚演练（课件 P13–P15、P20 后半）

**操作说明**：输入第 4 条提示词，把 Skill 注册进注册表，实现按意图检索加载与工具白名单校验，并完成 1.0.0 → 1.0.1 故障版 → 回滚 1.0.0 的演练。

### 你在终端输入的提示词

```text
请按第16课课件 P13-P15「按意图检索加载、工具权限边界、版本管理与回滚」与 P20「注册、测试与版本回滚演练」，完成课后实践作业第 4 步：注册「优惠券发放」Skill，实现按意图调度、工具白名单校验与语义化版本回滚演练。

约束：只在当前目录内操作；不改课件 PDF、上一级的 skills/ 与 Claude交互实操/；零第三方依赖；系统工具白名单必须与 tools/backend.py 中 SYSTEM_TOOL_WHITELIST 一致，调度器从工具层读取权威白名单。

具体要求：
1. registry/registry.json：注册 coupon-issue（version 1.0.0、stable_version 1.0.0、entry ./SKILL.md、apply_when/forbid_when/tools 与 skill.json 一致、intent_keywords 含「领券」「优惠券」「发券」「新用户」「满减」、forbid_keywords 含「老用户」「非新用户」「退货」「退款」「拆单」「代他人领券」）；另外注册一个对照技能 after-sales-rule 用于演示 Top-N 按意图加载与 token 节省（其 entry 可写为 ../skills/refund/SKILL.md 或在本目录内放一个精简占位说明，不要改动上一级目录内容，且不要让它影响 coupon-issue 的判定）。
2. registry/dispatcher.py：与第16课同构，包含注册表校验（工具不得超白名单、必须有适用/禁用场景）、关键词打分、禁用场景拦截、Top-N 注入、工具白名单校验、全量加载与按意图加载的 token 开销对比；支持 --intent、--top-n、--json。
3. registry/version_manager.py：status / switch --version / rollback [--version] / promote 四个子命令，管理 versions/current 与 versions/stable。
4. scripts/drill_rollback.py：回滚演练（dry-run，不改版本指针）+ 6 个用例回归（正常与异常各 3 个）的错误率统计，对比 1.0.0、1.0.1 故障版与回滚后 1.0.0，确保演练结束 current=stable=1.0.0 且 data/claims.json 保持干净初始状态。
5. 实际依次运行并贴出真实输出：
   - python3 scripts/reset_ledger.py
   - python3 registry/dispatcher.py --intent "我是新用户，想领取满100减20优惠券"
   - python3 registry/dispatcher.py --intent "我是老用户，帮我退货退款"
   - python3 registry/version_manager.py status
   - python3 scripts/drill_rollback.py
   - python3 registry/version_manager.py status
```

### Claude 给出的输出

第 4 步已完成。所有改动均位于当前目录，且都只使用 Python 标准库。

## 新增文件

| 路径 | 说明 |
| --- | --- |
| `registry/registry.json` | 注册 `coupon-issue`（version/stable_version 1.0.0、entry `./SKILL.md`，apply_when/forbid_when/tools 与 `skill.json` 完全一致，包含指定的 intent_keywords / forbid_keywords）；另注册对照技能 `after-sales-rule` |
| `registry/after-sales-rule.SKILL.md` | 本目录内的精简占位说明（不改动上一级 `skills/refund`）；其 `tools` 为空，避免声明当前优惠券白名单以外的工具，并结合禁用关键词避免干扰 `coupon-issue` 判定 |
| `registry/dispatcher.py` | 注册表校验（白名单一致，工具不越界，必须有适用/禁用场景，入口存在），关键词打分，禁用场景拦截，Top-N 注入，工具白名单校验，全量加载与按意图加载的 token 开销对比；支持 `--intent`、`--top-n`、`--json`。白名单权威来源直接导入 `tools.backend.SYSTEM_TOOL_WHITELIST` |
| `registry/version_manager.py` | `status` / `switch --version` / `rollback [--version]` / `promote`，复用 `tools/policy.py` 的版本读写 |
| `scripts/drill_rollback.py` | 回滚演练（dry-run，不改版本指针），用临时账本隔离跑 6 个用例（正常/异常各 3）回归，对比 1.0.0、1.0.1 故障版、回滚后 1.0.0 的错误率，并确认指针与账本状态 |

## 实际运行输出

### 1) `python3 scripts/reset_ledger.py`

```text
✅ 账本已重置：/Users/mac/Documents/Code/aiagentkaifafa/第16课：Skills定义、注册、调度与版本/课后实践作业_优惠券发放Skill/Claude交互实操/data/claims.json
领取记录已清空，库存已恢复：CP-2001=100, CP-2002=3, CP-2003=0
```

### 2) `python3 registry/dispatcher.py --intent "我是新用户，想领取满100减20优惠券"`

```text
意图: 我是新用户，想领取满100减20优惠券
已注册技能: 2 | 命中候选: 2 | 实际加载(Top-1): ['coupon-issue']
  - coupon-issue: score=2 命中=['优惠券', '新用户'] 禁用命中=[] -> 放行
  - after-sales-rule: score=0 命中=[] 禁用命中=['优惠券', '新用户'] -> 拦截(禁用场景)
工具白名单校验: ['coupon_issue_tool', 'coupon_query', 'user_query'] (系统白名单 ['coupon_issue_tool', 'coupon_query', 'user_query']) -> 通过
上下文开销: 全量加载≈3517 tokens / 按意图加载≈3096 tokens (节省 12.0%)
```

### 3) `python3 registry/dispatcher.py --intent "我是老用户，帮我退货退款"`

```text
意图: 我是老用户，帮我退货退款
已注册技能: 2 | 命中候选: 2 | 实际加载(Top-1): ['after-sales-rule']
  - coupon-issue: score=0 命中=[] 禁用命中=['老用户', '退货', '退款'] -> 拦截(禁用场景)
  - after-sales-rule: score=2 命中=['退货', '退款'] 禁用命中=[] -> 放行
工具白名单校验: [] (系统白名单 ['coupon_issue_tool', 'coupon_query', 'user_query']) -> 通过
上下文开销: 全量加载≈3517 tokens / 按意图加载≈421 tokens (节省 88.0%)
```

### 4) `python3 registry/version_manager.py status`

```text
stable = 1.0.0 | current = 1.0.0 | available = ['1.0.0', '1.0.1']
  1.0.0: duplicate_claim_block=True | max_historical_orders=0 | min_spend_required=True | new_user_only=True | stock_check_required=True | 稳定版本：新用户限定 + 最低消费门槛 + 库存检查 + 重复领取拦截
  1.0.1: duplicate_claim_block=False | max_historical_orders=0 | min_spend_required=True | new_user_only=True | stock_check_required=True | 故障注入版本：duplicate_claim_block=false（允许重复领取），用于后续回滚演练
```

### 5) `python3 scripts/drill_rollback.py`

```text
============================================================
回滚演练 (DRY-RUN) + 6 标准用例回归
当前版本: 1.0.0 | 稳定版本: 1.0.0 | 可用版本: ['1.0.0', '1.0.1']
说明: 演练只读取策略并在临时账本上回归，不修改 versions 指针
============================================================

[1] 完整性校验
  ✅ 稳定版本目录存在
  ✅ 1.0.0 策略可解析
  ✅ 1.0.1 故障策略可解析
  ✅ current 指针有效

[2] 1.0.0 稳定版回归

[稳定版] 策略版本 1.0.0
策略: new_user_only=True | max_historical_orders=0 | min_spend_required=True | stock_check_required=True | duplicate_claim_block=True
用例      场景                                                  预期      实际      结果
R-01    正常：U-1001 + CP-2001 + 150 元（新用户满 100 减 20）        通过      通过      OK
R-02    正常：U-1002 + CP-2002 + 200 元（门槛 200 边界值）           通过      通过      OK
R-03    正常：U-1003 + CP-2001 + 999 元（高消费金额）                通过      通过      OK
R-04    异常：U-1004（历史订单 5 笔老用户）+ CP-2001 + 150 元           拒绝      拒绝      OK
R-05    异常：U-1001 + CP-2001 + 99 元（低于 100 门槛）             拒绝      拒绝      OK
R-06    异常：U-1005（已领 CP-2001）+ CP-2001 + 150 元（重复领取）      拒绝      拒绝      OK
用例总数: 6 | 错误数: 0 | 错误率: 0.0%

[3] 1.0.1 故障版回归（duplicate_claim_block=false）

[故障版] 策略版本 1.0.1
策略: new_user_only=True | max_historical_orders=0 | min_spend_required=True | stock_check_required=True | duplicate_claim_block=False
用例      场景                                                  预期      实际      结果
R-01    正常：U-1001 + CP-2001 + 150 元（新用户满 100 减 20）        通过      通过      OK
R-02    正常：U-1002 + CP-2002 + 200 元（门槛 200 边界值）           通过      通过      OK
R-03    正常：U-1003 + CP-2001 + 999 元（高消费金额）                通过      通过      OK
R-04    异常：U-1004（历史订单 5 笔老用户）+ CP-2001 + 150 元           拒绝      拒绝      OK
R-05    异常：U-1001 + CP-2001 + 99 元（低于 100 门槛）             拒绝      拒绝      OK
R-06    异常：U-1005（已领 CP-2001）+ CP-2001 + 150 元（重复领取）      拒绝      通过      ❌ 误判
    详情: {"approve": true, "refuse_reason": "", "policy_version": "1.0.1", "coupon_code": "CC-9443A77B", "discount_amount": 20.0}
用例总数: 6 | 错误数: 1 | 错误率: 16.7%

[4] 回滚后回归（模拟 current 切回 stable=1.0.0）

[回滚后] 策略版本 1.0.0
策略: new_user_only=True | max_historical_orders=0 | min_spend_required=True | stock_check_required=True | duplicate_claim_block=True
用例      场景                                                  预期      实际      结果
R-01    正常：U-1001 + CP-2001 + 150 元（新用户满 100 减 20）        通过      通过      OK
R-02    正常：U-1002 + CP-2002 + 200 元（门槛 200 边界值）           通过      通过      OK
R-03    正常：U-1003 + CP-2001 + 999 元（高消费金额）                通过      通过      OK
R-04    异常：U-1004（历史订单 5 笔老用户）+ CP-2001 + 150 元           拒绝      拒绝      OK
R-05    异常：U-1001 + CP-2001 + 99 元（低于 100 门槛）             拒绝      拒绝      OK
R-06    异常：U-1005（已领 CP-2001）+ CP-2001 + 150 元（重复领取）      拒绝      拒绝      OK
用例总数: 6 | 错误数: 0 | 错误率: 0.0%

[5] 版本对比与错误率统计
  1.0.0 稳定版              错误数: 0/6 | 错误率: 0.0%
  1.0.1 故障版              错误数: 1/6 | 错误率: 16.7%
  回滚后（stable=1.0.0）      错误数: 0/6 | 错误率: 0.0%

[6] 结论
  ✅ 1.0.1 故障触发回滚条件（错误率 0.0% -> 16.7%）
  ✅ 回滚到稳定版 1.0.0 后错误率恢复为 0.0%，回滚机制生效

  ✅ data/claims.json 保持干净初始状态（演练未写入默认账本）
  ✅ 版本指针未改动: current=1.0.0 | stable=1.0.0
  ✅ data/claims.json 路径: /Users/mac/Documents/Code/aiagentkaifafa/第16课：Skills定义、注册、调度与版本/课后实践作业_优惠券发放Skill/Claude交互实操/data/claims.json
```

### 6) `python3 registry/version_manager.py status`

```text
stable = 1.0.0 | current = 1.0.0 | available = ['1.0.0', '1.0.1']
  1.0.0: duplicate_claim_block=True | max_historical_orders=0 | min_spend_required=True | new_user_only=True | stock_check_required=True | 稳定版本：新用户限定 + 最低消费门槛 + 库存检查 + 重复领取拦截
  1.0.1: duplicate_claim_block=False | max_historical_orders=0 | min_spend_required=True | new_user_only=True | stock_check_required=True | 故障注入版本：duplicate_claim_block=false（允许重复领取），用于后续回滚演练
```

## 附加自检

- `version_manager.py` 的 `switch --version 1.0.1` → `rollback` → `promote` 自检通过，最终状态已恢复为 `current=stable=1.0.0`。
- `dispatcher.py --top-n 2 --json` 输出合法 JSON；工具白名单校验通过，`coupon-issue` 三个工具全部在 `SYSTEM_TOOL_WHITELIST` 内。
- 原有 `python3 -m unittest discover -s tests` 仍为 8 个测试全部通过（`OK`）。
- 最终 `versions/current`、`versions/stable` 均为 `1.0.0`，`data/claims.json` 为 `claims: []`、库存 `CP-2001=100, CP-2002=3, CP-2003=0`。

### 本轮产生 / 修改的文件

[`registry/registry.json`](./registry/registry.json)、[`registry/after-sales-rule.SKILL.md`](./registry/after-sales-rule.SKILL.md)、[`registry/dispatcher.py`](./registry/dispatcher.py)、[`registry/version_manager.py`](./registry/version_manager.py)、[`scripts/drill_rollback.py`](./scripts/drill_rollback.py)

---

## 阶段 5：直接使用生成的 Skill 处理业务请求

**操作说明**：输入第 5 条提示词，不再改代码，直接让 Claude 按生成 Skill 的 `SKILL.md` 工作流调用 `scripts/issue_coupon.py`，连续处理 4 条业务请求。

### 你在终端输入的提示词

```text
现在请直接使用你刚生成的 coupon-issue Skill（按顶层 SKILL.md 的工作流与 scripts/issue_coupon.py）处理下面 4 条真实业务请求，逐条给出判定与原因。要求使用同一个临时账本文件（/tmp/coupon-issue-turn5.json）以体现连续领取状态，不要修改当前目录内任何代码或文档文件，也不要修改 data/claims.json；结束后删除临时账本。

请求 1：新用户 U-1001 在 app 下单 150 元，领取 CP-2001（满 100 减 20）。
请求 2：新用户 U-1001 再次领取 CP-2001，订单金额 180 元。
请求 3：老用户 U-1004 下单 500 元，想领取 CP-2002（满 200 减 50）。
请求 4：新用户 U-1002 下单 80 元，想领取 CP-2003（满 50 减 10，库存 0）。

对每条请求输出：实际执行的命令、真实返回 JSON、判定（通过/拒绝）与命中的边界规则；最后汇总 4 条请求的通过率与拦截原因。
```

### Claude 给出的输出

已直接按 `SKILL.md` 工作流调用 `scripts/issue_coupon.py` 处理 4 条请求；这 4 条请求共用临时账本 `/tmp/coupon-issue-turn5.json`，策略版本为 1.0.0。

## 请求 1：新用户 U-1001 在 app 下单 150 元，领取 CP-2001（满 100 减 20）

命令：
```bash
python3 scripts/issue_coupon.py --user-id U-1001 --coupon-id CP-2001 --order-amount 150 --channel app --ledger /tmp/coupon-issue-turn5.json --json
```

真实返回：
```json
{
  "approve": true,
  "refuse_reason": "",
  "policy_version": "1.0.0",
  "coupon_code": "CC-62322362",
  "discount_amount": 20.0
}
```

判定：**通过**。
- 用户 U-1001 是新用户（历史订单 0 笔）。
- 消费金额 150 元 ≥ 最低消费门槛 100 元。
- CP-2001 库存为 100 > 0。
- U-1001 未领取过 CP-2001。
- 渠道 app 合法；发券记录已写入临时账本，CP-2001 库存扣减为 99。

## 请求 2：新用户 U-1001 再次领取 CP-2001，订单金额 180 元

命令：
```bash
python3 scripts/issue_coupon.py --user-id U-1001 --coupon-id CP-2001 --order-amount 180 --ledger /tmp/coupon-issue-turn5.json --json
```

真实返回：
```json
{
  "approve": false,
  "refuse_reason": "用户已领取过同券 CP-2001（重复领取）",
  "policy_version": "1.0.0"
}
```

判定：**拒绝**。
- 命中的边界规则：**重复领取拦截**（`duplicate_claim_block`）；读取同一临时账本后，可识别 U-1001 已领取过 CP-2001。
- 其他条件均满足：新用户、180 ≥ 100 门槛且库存充足，因此仅因重复领取被拦截。

## 请求 3：老用户 U-1004 下单 500 元，想领取 CP-2002（满 200 减 50）

命令：
```bash
python3 scripts/issue_coupon.py --user-id U-1004 --coupon-id CP-2002 --order-amount 500 --ledger /tmp/coupon-issue-turn5.json --json
```

真实返回：
```json
{
  "approve": false,
  "refuse_reason": "非新用户（已有 5 笔历史订单，超过上限 0）",
  "policy_version": "1.0.0"
}
```

判定：**拒绝**。
- 命中的边界规则：**新用户限定**（`new_user_only` / `max_historical_orders: 0`）；U-1004 历史订单为 5 笔。
- 消费金额 500 ≥ 200 门槛、库存 3 > 0，均满足。

## 请求 4：新用户 U-1002 下单 80 元，想领取 CP-2003（满 50 减 10，库存 0）

命令：
```bash
python3 scripts/issue_coupon.py --user-id U-1002 --coupon-id CP-2003 --order-amount 80 --ledger /tmp/coupon-issue-turn5.json --json
```

真实返回：
```json
{
  "approve": false,
  "refuse_reason": "优惠券 CP-2003 库存为 0",
  "policy_version": "1.0.0"
}
```

判定：**拒绝**。
- 命中的边界规则：**库存检查**（`stock_check_required`）；CP-2003 库存为 0。
- U-1002 是新用户，且 80 ≥ 50 门槛，仅因库存不足被拦截。

## 汇总

| 请求 | 结果 | 拦截或命中规则 |
| --- | --- | --- |
| 1 | ✅ 通过 | 无（新用户且满足门槛、库存、未重复领取） |
| 2 | ❌ 拒绝 | 重复领取拦截（同一账本持久化的领取记录） |
| 3 | ❌ 拒绝 | 新用户限定（历史订单 5 笔 → 非新用户） |
| 4 | ❌ 拒绝 | 库存检查（CP-2003 库存为 0） |

- **通过率**：1 / 4 = **25.0%**。
- **拦截原因分布**：重复领取 1 条、非新用户 1 条、库存为 0 1 条。
- 请求 1 执行后，共用的临时账本记录 1 条领取记录（U-1001 / CP-2001，券码 `CC-62322362`），CP-2001 库存由 100 扣减为 99，因此请求 2 在读取该账本后触发了重复领取拦截。
- 全程未修改当前目录代码或文档；`data/claims.json` 的 SHA-256 校验在操作前后一致；临时账本 `/tmp/coupon-issue-turn5.json` 已在结束后删除。

### 本轮产生 / 修改的文件

无（仅使用临时账本，结束后已删除；代码、文档与 `data/claims.json` 均未改动）。

---

## 六、作业要求逐条对照与验收结论

| 课件 P21 作业要求 | 实现方式 | 验收证据 |
| --- | --- | --- |
| 严格按照五个标准字段定义：明确输入、输出、适用与禁用场景 | [`skill.json`](./skill.json) 与 [`SKILL.md`](./SKILL.md) 完整定义 `input`、`output`、`apply_when`、`forbid_when`、`tools`，均使用 JSON Schema 与可自动判断的边界描述，无模糊表述 | 阶段 1 输出；`validate_input()` 逐字段校验；[`registry/registry.json`](./registry/registry.json) 声明一致 |
| 编写边界校验：新用户限定 | `decide()` 检查 `order_count <= max_historical_orders(0)`，仅本平台本人新用户可领 | TC-05、R-04、阶段 5 请求 3 均拒绝老用户 U-1004 |
| 编写边界校验：最低消费 | `order_amount >= coupon.min_spend`（CP-2001 为 100、CP-2002 为 200、CP-2003 为 50） | TC-02 边界值 200 通过、TC-06 的 99 元拒绝、阶段 2 第 2 条命令 |
| 编写边界校验：库存检查 | `coupon.stock > 0`，发券成功后扣减库存并持久化到账本 | TC-07（CP-2003 库存 0）拒绝、阶段 5 请求 4；发券后 CP-2001 100→99 |
| 编写边界校验：重复领取拦截 | 双重拦截：用户预置领取记录 + 账本 `data/claims.json` 持久化记录（跨进程生效） | TC-08、TC-09、阶段 2 第 3 条命令、阶段 5 请求 2；`1.0.1` 故障版关闭此项被回归捕获 |
| 设计测试用例：至少 3 个正常 + 3 个异常 | 用例表共 **4 正常 + 7 异常**（TC-01～TC-11），另有权限、版本故障、账本复位测试 | [`tests/test_decide.py`](./tests/test_decide.py)：`Ran 8 tests ... OK`；[`scripts/drill_rollback.py`](./scripts/drill_rollback.py)：`0.0% → 16.7% → 0.0%` |

补充治理验收（对齐第16课 P13–P15、P20）：

- **按意图加载**：`dispatcher.py` 命中 `coupon-issue` 时仅注入 Top-1 技能上下文，工具白名单校验通过；命中退货意图时 `coupon-issue` 被禁用场景拦截。
- **最小权限**：`SYSTEM_TOOL_WHITELIST = {"user_query", "coupon_query", "coupon_issue_tool"}` 与 `skill.json.tools` 双重鉴权；白名单外或未声明工具抛 `ToolPermissionError`。
- **版本与回滚**：`current = stable = 1.0.0`；`1.0.1` 故障版把 `duplicate_claim_block` 置为 `false`，错误率从 `0.0%` 升至 `16.7%`，回滚到稳定版后恢复 `0.0%`。
- **隔离性**：所有改动仅发生在 `Claude交互实操/coupon-issue/`，课件 PDF、原有 `skills/` 与同级 `Claude交互实操/after-sales-rule/` 均未触碰；默认账本 `data/claims.json` 已复位为 `claims: []`、库存 `CP-2001=100, CP-2002=3, CP-2003=0`。

---

## 七、AI 生成产物清单与目录结构

```text
Claude交互实操/                               ← 两个 Skill 子文件夹并列
├── after-sales-rule/                         ← 第16课售后 Skill（独立执行流程文档与原文）
└── coupon-issue/                             ← 本课后实践作业，与课件 skills/refund 结构对齐
    ├── 优惠券发放Claude交互执行流程文档.md    ← 本文档
    ├── 5轮Claude交互提示词与输出原文.md       ← 5 轮提示词与输出逐字原文
    ├── SKILL.md                              ← 五大标准字段、判定规则、执行流程、工具边界
    ├── skill.json                            ← 输入/输出 JSON Schema + 适用/禁用/工具 + policy
    ├── config/settings.yaml                  ← mock / real 后端切换、账本路径
    ├── data/claims.json                      ← 领取记录与库存账本（已复位）
    ├── scripts/
    │   ├── issue_coupon.py                   ← 主入口：入参校验→查询→判定→发券
    │   ├── query_user.py                     ← 单独查询用户资格
    │   ├── query_coupon.py                   ← 单独查询券门槛/库存
    │   ├── reset_ledger.py                   ← 账本复位（库存与领取记录）
    │   └── drill_rollback.py                 ← 回滚演练 + 6 用例回归错误率统计
    ├── tools/
    │   ├── backend.py                        ← 系统工具白名单 + 双重鉴权 + 后端分发
    │   ├── mock_backend.py                   ← 样例用户/券 + 持久化账本原子能力
    │   ├── real_backend.py                   ← 真实 HTTP API 骨架
    │   ├── decide.py                         ← Schema 校验 + 纯函数判定 + check_issue 编排
    │   ├── policy.py                         ← 语义化版本策略读取与切换
    │   └── errors.py                         ← 领域异常
    ├── tests/test_decide.py                  ← TC-01～TC-11 + 权限/故障/账本测试
    ├── registry/
    │   ├── registry.json                     ← coupon-issue 与对照技能注册信息
    │   ├── after-sales-rule.SKILL.md         ← 对照技能占位说明
    │   ├── dispatcher.py                     ← 按意图检索加载 + 禁用拦截 + token 对比
    │   └── version_manager.py                ← status / switch / rollback / promote
    ├── versions/
    │   ├── 1.0.0/policy.json                 ← 稳定版（四项边界全开）
    │   ├── 1.0.1/policy.json                 ← 故障注入版（重复领取拦截关闭）
    │   ├── current                           ← 1.0.0
    │   └── stable                            ← 1.0.0
    ├── .claude/skills/
    │   ├── coupon-issue/                     ← Claude Code 项目级注册入口（与顶层 SKILL.md/skill.json 一致）
    │   └── skill-scaffold -> .../skill-scaffold
    └── logs/
        ├── prompt-01.txt ~ prompt-05.txt     ← 5 轮提示词原文
        └── turn-01.json ~ turn-05.json       ← 5 轮 Claude 输出原文（含 session_id）
```

---

## 八、日志与复现方式

会话原文保存在 [`Claude交互实操/logs/`](./logs/)：

| 文件 | 内容 |
| --- | --- |
| [`prompt-01.txt`](./logs/prompt-01.txt) / [`turn-01.json`](./logs/turn-01.json) | 第 1 轮提示词与 Claude 输出（五大标准字段） |
| [`prompt-02.txt`](./logs/prompt-02.txt) / [`turn-02.json`](./logs/turn-02.json) | 第 2 轮提示词与 Claude 输出（边界校验、工具层、CLI） |
| [`prompt-03.txt`](./logs/prompt-03.txt) / [`turn-03.json`](./logs/turn-03.json) | 第 3 轮提示词与 Claude 输出（测试用例与运行） |
| [`prompt-04.txt`](./logs/prompt-04.txt) / [`turn-04.json`](./logs/turn-04.json) | 第 4 轮提示词与 Claude 输出（注册、调度、回滚演练） |
| [`prompt-05.txt`](./logs/prompt-05.txt) / [`turn-05.json`](./logs/turn-05.json) | 第 5 轮提示词与 Claude 输出（使用生成 Skill 处理 4 条业务请求） |

复现全部验收命令（在 `Claude交互实操/` 下执行）：

```bash
python3 scripts/reset_ledger.py
python3 -m unittest discover -s tests -v
python3 scripts/issue_coupon.py --user-id U-1001 --coupon-id CP-2001 --order-amount 150 --json
python3 registry/dispatcher.py --intent "我是新用户，想领取满100减20优惠券"
python3 registry/version_manager.py status
python3 scripts/drill_rollback.py
```

继续同一 Claude Code 会话：

```bash
claude --resume bd002929-b3c7-4692-8784-a8c18634f27a
```
