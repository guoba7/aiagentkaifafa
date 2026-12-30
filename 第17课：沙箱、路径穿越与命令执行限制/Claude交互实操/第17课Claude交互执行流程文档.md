# 第17课 Claude Code 交互执行流程文档（用 Claude 生成 skills-box）

> 执行日期：2026-12-30
> 课程目录：`/Users/mac/Documents/Code/aiagentkaifafa/第17课：沙箱、路径穿越与命令执行限制`
> 隔离实操目录：`./skills-box/`（即 `Claude交互实操/skills-box/`，与课件原有 `skills-box/` 完全隔离，**未改动课件代码任何文件**）
> 会话 ID：`5d9a64d2-b89c-43e3-8ba5-c7492b0dadb5`（同一会话连续 6 轮，可用 `claude --resume 5d9a64d2-b89c-43e3-8ba5-c7492b0dadb5` 继续）
> 模型：Claude Code `2.1.358` + `deepseek-flash[1m]`
> 逐字原文：[6轮Claude交互提示词与输出原文.md](./6轮Claude交互提示词与输出原文.md)；原始会话日志：`logs/prompt-01.txt` ~ `logs/prompt-06.txt`、`logs/turn-01.json` ~ `turn-06.json`、`logs/session.json`。
>
> 本文档按**真实终端会话回放**整理：从打开终端、进入隔离目录、启动 Claude Code，到逐轮输入提示词、Claude 自主创建 75 个项目文件、每轮自行运行验收命令并修复，最后由本人独立复跑确认 16/16 实验室与 141 个单元测试通过，且课件原有 `skills-box/` 70 个文件 100% 对齐。

---

## 一、打开终端并启动 Claude Code

### 步骤 1｜确认 Claude Code 与模型可用

```bash
/usr/local/bin/claude --version
```

实测：`2.1.358 (Claude Code)`；`~/.claude/settings.json` 中已配置 `ANTHROPIC_BASE_URL`、`ANTHROPIC_AUTH_TOKEN` 与 `ANTHROPIC_MODEL=deepseek-flash[1m]`（与第16课相同模型）。

### 步骤 2｜建立隔离实操目录

```bash
ROOT="/Users/mac/Documents/Code/aiagentkaifafa/第17课：沙箱、路径穿越与命令执行限制"
mkdir -p "$ROOT/Claude交互实操/skills-box" "$ROOT/Claude交互实操/logs"
cd "$ROOT/Claude交互实操/skills-box"
```

**隔离约束（每轮提示词都会重申）**：只允许在当前目录内创建/修改文件；严禁写入上级或更上层目录，尤其禁止触碰 `../skills-box/`；全部使用 Python 3.9+ 标准库；靶机只监听 `127.0.0.1`，不主动加载系统级隔离。

### 步骤 3｜启动 Claude Code

交互方式（人工逐轮粘贴提示词）：

```bash
claude
```

本次为完整捕获每轮提示词与输出原文，采用同一会话的非交互等价调用（第 1 轮不带 `--resume`，第 2–6 轮带 `--resume <会话ID>`）：

```bash
claude -p "$(cat ../logs/prompt-01.txt)" --dangerously-skip-permissions --output-format json > ../logs/turn-01.json
claude -p "$(cat ../logs/prompt-02.txt)" --dangerously-skip-permissions --output-format json --resume 5d9a64d2-b89c-43e3-8ba5-c7492b0dadb5 > ../logs/turn-02.json
# 第 3~6 轮同理，依次替换 prompt-0N.txt / turn-0N.json
```

> `--dangerously-skip-permissions` 仅用于在隔离目录里自动复现；人工交互时直接运行 `claude` 并在权限确认时放行即可。本次 6 轮总耗时约 25.0 分钟，会话累计 token 输入 84,794 / 输出 344,104（各轮用量见原文文档）。

### 会话总览

| 轮次 | 对应课件/代码结构 | 提示词要点 | Claude 产出 | 本轮实测 |
| --- | --- | --- | --- | --- |
| 1 | 纵深防御 7 层与实验契约 | 建项目骨架、README、docs/00、Result 与 harness 自动发现机制 | 17 个文件（框架 + 7 域包） | `结果：0/0 通过`；框架自测 16 tests OK |
| 2 | 系统安全 + 应用安全 | 3 个核心 guard + 7 个实验室，坚持「先复现漏洞、再验证防御」 | 13 个新文件 | `结果：7/7 通过`；37 tests OK |
| 3 | 网络安全 + 数据安全 | 6 个核心 guard + 5 个实验室（SSRF、DNS rebinding、密钥脱敏等） | 14 个新文件 | `结果：12/12 通过`；70 tests OK |
| 4 | 身份 / 监控 / 供应链 | 补齐 3 域 guard、sandbox_runner 与 4 个实验室 | 16 个新文件 | `结果：16/16 通过`；99 tests OK |
| 5 | 回归与交付收口 | 补齐单元测试、整体回归、README 追加复现记录 | 修改 3 个文件 | `16/16 通过`；119 tests OK |
| 6 | 与课件完整版文件对齐 | 补 7 篇分域 docs、3 个应用层 guard、4 个系统级规则文件 + 22 个单测 | 15 个新文件 + 改 README | `16/16 通过`；141 tests OK；`SECCOMP_JSON_OK` |

---

## 阶段 1：搭建骨架与实验框架

**提示词要点**（[`prompt-01.txt`](./logs/prompt-01.txt) 原文）：要求按第17课课堂代码结构生成 README、docs/00-overview.md、`labs/common/result.py`、`labs/common/harness.py` 及 7 个安全域包；明确 harness 契约 `NAME` / `DESCRIPTION` / `vulnerable() -> Result` / `defended() -> Result`，PASS 条件为 `vuln.ok and defd.ok`，末尾输出「结果：X/Y 通过」并以失败数作为退出码。

**Claude 输出**（[`turn-01.json`](./logs/turn-01.json) 的 `result`，耗时 193.1s）：

```text
$ python3 -m labs.common.harness ; echo "EXIT=$?"
结果：0/0 通过
EXIT=0

$ python3 -m unittest discover -s tests -v
Ran 16 tests in 0.011s
OK
```

Claude 在交付说明中明确了 PASS 判定规则：只有同时提供 `vulnerable()` 与 `defended()` 的模块才纳入统计；异常或导入失败按 FAIL 计入，不被静默忽略；`Result.detail` 仅用于证据展示。它还临时加过一个实验模块验证表格与退出码，验证后删除。

---

## 阶段 2：系统安全 + 应用安全（3 guard + 7 实验室）

**提示词要点**（[`prompt-02.txt`](./logs/prompt-02.txt) 原文）：实现 `fs_guard`（`normalize` / `resolve_against_root` / `safe_read`，`realpath + commonpath` 防穿越与软链）、`caps_guard`（默认拒绝 + 白名单能力）、`input_guard`（shell 元字符与危险命令检测），并生成 `path_traversal`、`symlink`、`privilege_escalation`、`command_injection`、`rce`、`sql_injection`、`upload` 七个实验室。

**Claude 输出**（[`turn-02.json`](./logs/turn-02.json) 的 `result`，耗时 272.3s）：

```text
path_traversal        PASS
privilege_escalation  PASS
symlink               PASS
command_injection     PASS
rce                   PASS
sql_injection         PASS
upload                PASS

结果：7/7 通过
EXIT=0

$ python3 -m unittest discover -s tests -v
Ran 37 tests in 0.033s
OK
```

实现要点：`fs_guard` 对逐层 URL 解码结果也做边界检查；`caps_guard` 默认策略不向任何主体授予 `sudo`/`chown`；`input_guard` 检出 `; | &`、反引号、`$()`、换行与 NUL 等元字符。

---

## 阶段 3：网络安全 + 数据安全（6 guard + 5 实验室）

**提示词要点**（[`prompt-03.txt`](./logs/prompt-03.txt) 原文）：实现 `ssrf_guard`（阻断回环/私网/链路本地/`169.254.169.254`/localhost）、`proxy_guard`（`GuardHandler` 拒绝 403，绑定随机端口，避免硬编码 8080）、`dns_policy`、`secret_guard`（密钥文件黑名单 + 假私钥/AKIA/高熵内容扫描）、`masker`、`crypto_helper`，并生成 `ssrf`、`dns_rebinding`、`egress`、`sensitive_leak`、`log_masking` 五个实验室。

**Claude 输出**（[`turn-03.json`](./logs/turn-03.json) 的 `result`，耗时 365.0s）：

```text
path_traversal        PASS
privilege_escalation  PASS
symlink               PASS
ssrf                  PASS
dns_rebinding         PASS
egress                PASS
command_injection     PASS
rce                   PASS
sql_injection         PASS
upload                PASS
log_masking           PASS
sensitive_leak        PASS

结果：12/12 通过
EXIT=0

$ python3 -m unittest discover -s tests -v
Ran 70 tests in 3.081s
OK
```

`ssrf_guard` 支持注入本地 `resolver`，任一解析结果不安全即整体拒绝；所有 DNS 与网络实验均为本地模拟，不发外网请求；所有密钥均为合成假数据。

---

## 阶段 4：身份、监控、供应链与沙箱封装（补齐至 16 实验室）

**提示词要点**（[`prompt-04.txt`](./logs/prompt-04.txt) 原文）：实现 `auth_guard`、`acl_guard`、`session_guard`、`audit_logger`、`anomaly_detector`、`dep_audit`（离线漏洞规则表）、`signature_check`、`sandbox_runner`（仅构造 profile/命令、不主动加载系统隔离），并补齐 `auth_bypass`、`idor`、`audit_detection`、`dep_audit` 四个实验室。

**Claude 输出**（[`turn-04.json`](./logs/turn-04.json) 的 `result`，耗时 333.6s）：

```text
结果：16/16 通过
EXIT=0
LAB_COUNT=16

$ python3 -m unittest discover -s tests -v
Ran 99 tests in 3.539s
OK
```

至此 7 个安全域、16 个实验室全部齐备：system 3、network 3、application 4、identity 2、data 2、monitoring 1、supply_chain 1。

---

## 阶段 5：单元测试补齐、整体回归与交付收口

**提示词要点**（[`prompt-05.txt`](./logs/prompt-05.txt) 原文）：把 `tests/test_guards.py` 扩充到不少于 20 个独立用例，覆盖 8 类核心 guard；依次复跑 harness 与 unittest，要求 16/16 与全绿；在 README 末尾追加「复现记录」小节并给出交付总结与未覆盖范围。

**Claude 输出**（[`turn-05.json`](./logs/turn-05.json) 的 `result`，耗时 64.8s）：`tests/test_guards.py` 从 21 个用例增至 41 个，覆盖 `fs_guard`、`caps_guard`、`input_guard`、`ssrf_guard`、`secret_guard`、`masker`、`acl_guard`、`dep_audit`；总文件数 60，16/16 实验室通过、119 个单元测试 OK。

---

## 阶段 6：与课件完整版文件对齐补齐

**为什么前 5 轮有差异**：第 1~5 轮提示词把验收目标定义为「7 大安全域、16 个实验室、核心 guard + 单元测试」，并没有要求落盘 7 篇分域文档与系统级隔离规则文件；同时允许 Claude 自行增补单元测试，因此 5 轮结束是 60 个文件、缺 14 个课件文件（7 篇 `docs/01`~`07`、3 个应用层补充 guard、4 个 pf/seatbelt/seccomp 规则文件），但多了 4 个测试文件与 `docs/__init__.py`。这不是功能缺失，而是**提示词范围差异**——把「可运行闭环」当成了全部交付物。

**提示词要点**（[`prompt-06.txt`](./logs/prompt-06.txt) 原文）：沿用同一会话与隔离约束，按明确契约补齐 14 个文件：每篇分域文档统一「威胁模型 / 防御原理 / 实现流程讲解 / 上手」四节并引用本目录真实模块；`deser_guard`（仅 json、拒绝 pickle/yaml 与危险导入特征）、`sql_guard`（归一化 + 注释/恒真/堆叠/关键字检出 + 参数化示例）、`upload_guard`（文件名净化 + 扩展名白名单 + 魔数嗅探）；4 个规则文件仅作语法参考、不加载；另补 `tests/test_application_guards.py`（22 用例）与 README 导航、复现记录更新。

**Claude 输出**（[`turn-06.json`](./logs/turn-06.json) 的 `result`，耗时 272.3s）：新建 15 个文件、修改 README.md；`结果：16/16 通过`、`Ran 141 tests OK`、`SECCOMP_JSON_OK`；最终 75 个文件，7 篇分域文档均 49~61 行且四节齐全。

### 本人独立复跑确认（不依赖 Claude 自报）

```bash
cd "$ROOT/Claude交互实操/skills-box"
env -u PYTHONPATH /usr/bin/python3 -m labs.common.harness ; echo "HARNESS_EXIT=$?"
env -u PYTHONPATH /usr/bin/python3 -m unittest discover -s tests 2>&1 | tail -4
env -u PYTHONPATH /usr/bin/python3 -m json.tool runtime/system/seccomp/default.json >/dev/null && echo SECCOMP_JSON_OK
env -u PYTHONPATH /usr/bin/python3 -m compileall -q labs runtime tests docs && echo COMPILE_OK
```

最终实测：

```text
结果：16/16 通过
HARNESS_EXIT=0

Ran 141 tests in 3.735s
OK
SECCOMP_JSON_OK
COMPILE_OK
```

逐文件对比：课件原有 `skills-box/` 的 70 个文件 **100% 覆盖（缺 0）**；生成版另有 5 个增量文件（`docs/__init__.py` 与 4 个额外单元测试文件）。`git status` 中仅新增 `Claude交互实操/`，课件原有 `skills-box/` 未被修改。

---

## 七、产物盘点与版本差异

| 维度 | 课件原有 `skills-box/` | Claude 生成版 `Claude交互实操/skills-box/`（第 6 轮后） |
|---|---:|---:|
| 项目文件数 | 70 | 75（不含 `__pycache__`；课件 70 个文件 0 缺失） |
| 安全域 | 7 | 7 |
| 实验室 | 16 | 16（名称与域分布一致） |
| 防护原语 | 7 域核心 + 应用层 deser/sql/upload 补充 | 7 域核心 + deser/sql/upload 补充（契约一致、实现独立） |
| 单元测试 | 28 | 141（额外覆盖 harness、网络/数据/身份监控/供应链与应用层 3 guard） |
| 文档 | 8 篇 `docs/00`~`07` | `README.md` + 8 篇 `docs/00`~`07`（四节结构）+ `docs/__init__.py` |
| 系统级隔离规则文件 | seatbelt/seccomp/pf 规则齐全 | pf `egress.rules` / `ssrf_block.rules`、seatbelt `default.sb`、seccomp `default.json` 均齐备（仅语法参考，不加载） |

> 生成版是**按课件结构与契约从零生成的独立复现版**，并非逐字节复制。前 5 轮的文件差异已由第 6 轮补全，现为「课件文件全对齐 + 更细粒度单元测试」；两个版本的共同边界是均不主动加载系统级隔离、不发起真实外网请求。

---

## 八、明确未覆盖范围与排障

**未覆盖**：真实系统级 `sandbox-exec`/`pfctl`/`seccomp` 加载；真实外网 HTTP 与真实 DNS rebinding；生产级 KMS/HSM 与实时漏洞情报；真实用户/凭据/生产系统。所有演示数据均为合成假数据，靶机仅本地模拟或回环。

| 现象 | 原因 | 处理 |
|---|---|---|
| Claude 输出被截断或单轮超时 | 单轮生成 10+ 文件、输出 token 较大（本轮最多 83,457） | 保持每轮粒度在 3–6 个 guard + 4–7 个 lab；用 `--output-format json` 落盘，再读 `result` 字段 |
| 后续轮次丢失上下文 | 未传 `--resume` | 始终使用同一会话 ID 串联；可用 `claude --resume 5d9a64d2-b89c-43e3-8ba5-c7492b0dadb5` |
| WorkBuddy 沙箱下 `open()` 被拦截 | 注入 `PYTHONPATH` sitecustomize | 验收命令加 `env -u PYTHONPATH`；普通终端无需 |
| stderr 出现 `[claude-code:unrecognized_model]` | 自定义网关模型名的提示性日志，不影响退出码 | 只要 `is_error=false` 且 `result` 完整即可忽略 |

## 九、一键复现提示词顺序

按 [6轮Claude交互提示词与输出原文.md](./6轮Claude交互提示词与输出原文.md) 中第 1~6 轮的 `prompt` 代码块依次输入同一 `claude` 会话即可（第 2 轮起带 `--resume <会话ID>`）；每轮结束按对应阶段的 `python3 -m labs.common.harness` 与 `python3 -m unittest discover -s tests -v` 验收，最终应为 16/16、141 tests OK、`SECCOMP_JSON_OK` 与 `COMPILE_OK`。若只需「可运行闭环」而不需要分域文档与系统级规则素材，可停在第 5 轮（60 文件、119 tests OK）。
