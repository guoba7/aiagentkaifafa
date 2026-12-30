# 第17课：沙箱、路径穿越与命令执行限制

- **课程名称**：沙箱、路径穿越与命令执行限制
- **所属模块**：模块三 · MCP、Skills 与沙箱
- **对应节次**：3-4 节
- **课程观看链接**：https://kj7tb.xetslk.com/sl/3W1vHK
- **课件**：[第17课 沙箱路径穿越与命令执行限制.pdf](./第17课%20沙箱路径穿越与命令执行限制.pdf)（22 页，由原 PPTX 转换）
- **课件与课件源**：[飞书学习资料库](https://my.feishu.cn/docx/Q26rdFQ9Jo7SXRxgvAdcUCg7nJd)（在对应节次查看课件）
- **终端交互实操文档**：[终端交互实操文档.md](./终端交互实操文档.md) — 课件第18—21页的实操步骤、课后作业、真实终端命令与输出、排障速查
- **实操代码**：[`lesson17_practice.py`](./lesson17_practice.py)（实操驱动）与 [`skills-box/`](./skills-box/README.md)（7 大安全域、16 个实验室、28 个单元测试）
- **Claude 交互实操**：[第17课Claude交互执行流程文档.md](./Claude交互实操/第17课Claude交互执行流程文档.md) — 用 Claude Code 分 6 轮从零生成独立 `skills-box`（含与课件 70 个文件对齐补齐）的完整交互过程；[6轮Claude交互提示词与输出原文.md](./Claude交互实操/6轮Claude交互提示词与输出原文.md) 提供逐字提示词与输出

## 实操内容概览

依据课件 PDF 第18—21页，结合 `skills-box/` 的真实防护模块完成全部实操与课后作业；**未修改 skills-box 任何源码**，`lesson17_practice.py` 仅把 guard 原语组装为仅监听 `127.0.0.1` 随机端口的本地靶机与拦截代理。

| 课件页 | 主题 | 执行的验证 | 实测结果 |
| --- | --- | --- | --- |
| 第18页 | 实操步骤 1：路径穿越攻击测试 | `../../../etc/passwd`、URL 编码穿越、软链逃逸、绝对路径 | 4/4 攻击 403，合法 `public.txt` 200 |
| 第19页 | 实操步骤 2：越权命令执行测试 | `sudo`、分号注入、10 秒强制 kill、100KB 输出截断 | 4/4 原 Payload 403 + 2 项兜底真实触发（10.13s kill、102400B 截断） |
| 第20页 | 实操步骤 3：网络与密钥泄露测试 | SSRF 内网/云元数据、密钥文件黑名单、密钥内容特征扫描 | 3/3 SSRF 403 + 2/2 密钥文件 403 + 1/1 内容扫描 403 |
| 第21页 | 课程小结与课后作业 | 四类 Payload 完整渗透测试 + 能力收敛对照 | **18/18 达标**，附修复建议与未覆盖范围 |

基线：`python3 -m labs.common.harness` 16/16 实验室通过；`python3 -m unittest discover -s tests -v` 28 个 guard 单元测试通过。完整命令、逐条输出、结论解读与修复建议见 [终端交互实操文档.md](./终端交互实操文档.md)。

另有一套隔离的 **Claude 生成版**：在 [`Claude交互实操/skills-box/`](./Claude交互实操/skills-box/README.md) 内由 Claude Code 同一会话 6 轮从零生成 75 个项目文件（7 大安全域、16 个实验室、141 个单元测试，课件原有 70 个文件 100% 覆盖并多 5 个增量测试/包文件），独立复跑 16/16、141 tests OK、`SECCOMP_JSON_OK`，课件原有 `skills-box/` 零改动。前 5 轮与课件的文件差异来自提示词范围（未要求分域文档与系统级规则素材），已由第 6 轮补齐。完整交互见 [第17课Claude交互执行流程文档.md](./Claude交互实操/第17课Claude交互执行流程文档.md)。

## 文件导航（点击打开，新页面）

### 入口与课件

- [**第17课 沙箱路径穿越与命令执行限制.pdf**](./第17课%20沙箱路径穿越与命令执行限制.pdf) — 22 页课件 PDF
- [**终端交互实操文档.md**](./终端交互实操文档.md) — 第18—21页实操与课后作业的终端命令、真实输出与排障速查
- [**lesson17_practice.py**](./lesson17_practice.py) — 本地回环靶机与实操驱动脚本
- [**第17课Claude交互执行流程文档.md**](./Claude交互实操/第17课Claude交互执行流程文档.md) — 用 Claude 生成 skills-box 的 6 轮会话流程、差异补齐与验收
- [**6轮Claude交互提示词与输出原文.md**](./Claude交互实操/6轮Claude交互提示词与输出原文.md) — 逐字提示词与 Claude 输出原文
- [**Claude 生成版 skills-box/README.md**](./Claude交互实操/skills-box/README.md) — 生成版产物说明与复现记录

### `skills-box/` — 课件代码（标准库实现，无第三方依赖）

- [**skills-box/README.md**](./skills-box/README.md) — 代码总览、目录结构与运行方式

**文档**（`docs/`）：

- [00-overview.md](./skills-box/docs/00-overview.md) · [01-system-security.md](./skills-box/docs/01-system-security.md) · [02-network-security.md](./skills-box/docs/02-network-security.md) · [03-application-security.md](./skills-box/docs/03-application-security.md)
- [04-identity-access.md](./skills-box/docs/04-identity-access.md) · [05-data-security.md](./skills-box/docs/05-data-security.md) · [06-runtime-observability.md](./skills-box/docs/06-runtime-observability.md) · [07-supply-chain.md](./skills-box/docs/07-supply-chain.md)

**实验室**（`labs/`，16 个漏洞复现与防御对照）：

- 公共框架：[labs/common/harness.py](./skills-box/labs/common/harness.py) · [labs/common/result.py](./skills-box/labs/common/result.py)
- 系统安全：[path_traversal.py](./skills-box/labs/system/path_traversal.py) · [symlink.py](./skills-box/labs/system/symlink.py) · [privilege_escalation.py](./skills-box/labs/system/privilege_escalation.py)
- 应用安全：[command_injection.py](./skills-box/labs/application/command_injection.py) · [rce.py](./skills-box/labs/application/rce.py) · [sql_injection.py](./skills-box/labs/application/sql_injection.py) · [upload.py](./skills-box/labs/application/upload.py)
- 网络安全：[ssrf.py](./skills-box/labs/network/ssrf.py) · [dns_rebinding.py](./skills-box/labs/network/dns_rebinding.py) · [egress.py](./skills-box/labs/network/egress.py)
- 身份与数据：[auth_bypass.py](./skills-box/labs/identity/auth_bypass.py) · [idor.py](./skills-box/labs/identity/idor.py) · [sensitive_leak.py](./skills-box/labs/data/sensitive_leak.py) · [log_masking.py](./skills-box/labs/data/log_masking.py)
- 监控与供应链：[audit_detection.py](./skills-box/labs/monitoring/audit_detection.py) · [dep_audit.py](./skills-box/labs/supply_chain/dep_audit.py)

**防护模块**（`runtime/`，guard 原语与系统级隔离配置）：

- 系统层：[fs_guard.py](./skills-box/runtime/system/fs_guard.py) · [caps_guard.py](./skills-box/runtime/system/caps_guard.py) · [sandbox_runner.py](./skills-box/runtime/system/sandbox_runner.py) · [default.sb](./skills-box/runtime/system/seatbelt/default.sb) · [default.json](./skills-box/runtime/system/seccomp/default.json)
- 网络层：[ssrf_guard.py](./skills-box/runtime/network/ssrf_guard.py) · [proxy_guard.py](./skills-box/runtime/network/proxy_guard.py) · [dns_policy.py](./skills-box/runtime/network/dns_policy.py) · [egress.rules](./skills-box/runtime/network/pf/egress.rules) · [ssrf_block.rules](./skills-box/runtime/network/pf/ssrf_block.rules)
- 应用层：[input_guard.py](./skills-box/runtime/application/input_guard.py) · [deser_guard.py](./skills-box/runtime/application/deser_guard.py) · [sql_guard.py](./skills-box/runtime/application/sql_guard.py) · [upload_guard.py](./skills-box/runtime/application/upload_guard.py)
- 身份与数据层：[auth_guard.py](./skills-box/runtime/identity/auth_guard.py) · [acl_guard.py](./skills-box/runtime/identity/acl_guard.py) · [session_guard.py](./skills-box/runtime/identity/session_guard.py) · [secret_guard.py](./skills-box/runtime/data/secret_guard.py) · [masker.py](./skills-box/runtime/data/masker.py) · [crypto_helper.py](./skills-box/runtime/data/crypto_helper.py)
- 监控与供应链：[audit_logger.py](./skills-box/runtime/monitoring/audit_logger.py) · [anomaly_detector.py](./skills-box/runtime/monitoring/anomaly_detector.py) · [signature_check.py](./skills-box/runtime/supply_chain/signature_check.py) · [dep_audit.py](./skills-box/runtime/supply_chain/dep_audit.py)

**单元测试**：[tests/test_guards.py](./skills-box/tests/test_guards.py)

## 快速复现

```bash
ROOT="/Users/mac/Documents/Code/aiagentkaifafa/第17课：沙箱、路径穿越与命令执行限制"

# 基线：16 个实验室 + 28 个单元测试
(cd "$ROOT/skills-box" && env -u PYTHONPATH /usr/bin/python3 -m labs.common.harness)
(cd "$ROOT/skills-box" && env -u PYTHONPATH /usr/bin/python3 -m unittest discover -s tests -v)

# 第18—21页全部实操与课后作业
(cd "$ROOT" && env -u PYTHONPATH /usr/bin/python3 lesson17_practice.py)
```

> `env -u PYTHONPATH` 用于规避 WorkBuddy 沙箱注入的 `PYTHONPATH` shim 对 `open()` 的拦截；在普通终端中直接运行即可，不需要该前缀。

## 说明

本目录包含课件 PDF、完整 `skills-box/` 代码、实操驱动脚本与 [终端交互实操文档.md](./终端交互实操文档.md)。观看课程请点击上方「课程观看链接」；课件可直接在本页「课件浏览」或点击上方 PDF 链接查看；实操步骤与课后作业的完整证据链见终端交互实操文档。
