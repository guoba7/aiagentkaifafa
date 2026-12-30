# 第17课「用 Claude 生成 skills-box」｜6 轮 Claude 交互提示词与输出原文

> 会话 ID：`5d9a64d2-b89c-43e3-8ba5-c7492b0dadb5`（同一会话连续 6 轮，可用 `claude --resume 5d9a64d2-b89c-43e3-8ba5-c7492b0dadb5` 继续）
> 模型：Claude Code `2.1.358` + `deepseek-flash[1m]`
> 执行目录：`Claude交互实操/skills-box/`（隔离目录，未改动课件原有 `skills-box/`）
> 来源：`logs/prompt-01.txt` ~ `prompt-06.txt` 与 `logs/turn-01.json` ~ `turn-06.json` 的 `result` 字段；以下提示词与输出均逐字导出、未做删改。
> 结构化整理版：[第17课Claude交互执行流程文档.md](./第17课Claude交互执行流程文档.md)

---

## 第 1 轮｜搭建项目骨架与实验框架（README / docs / harness / Result）

会话记录：[`logs/prompt-01.txt`](./logs/prompt-01.txt) · [`logs/turn-01.json`](./logs/turn-01.json) · token：输入 18633 / 输出 44920

### 提示词原文（[`prompt-01.txt`](./logs/prompt-01.txt)）

```text
请按第17课《沙箱、路径穿越与命令执行限制》的课堂代码结构，从零生成一套可运行的安全沙箱学习项目 skills-box 的骨架与实验框架。

【隔离约束｜必须遵守】
- 当前工作目录就是本次新建的独立实操目录：Claude交互实操/skills-box/。
- 只允许在当前目录内创建/修改文件；严禁写入上一级或更上层目录，尤其禁止触碰 ../skills-box/ 与课件其他文件。
- 全部使用 Python 3.9+ 标准库，禁止第三方依赖；靶机只监听 127.0.0.1，不修改系统防火墙/沙箱配置。

【本轮产出】
1. README.md：说明纵深防御 7 层模型（系统、网络、应用、身份与访问控制、数据、运行时与监控、供应链）、目录结构、快速上手命令（python3 -m labs.common.harness 与 python3 -m unittest discover -s tests -v）、环境依赖与安全边界（仅回环、pfctl 只语法校验、不主动加载系统级隔离）。
2. docs/00-overview.md：7 层纵深防御总览与「先复现攻击成功、再验证防御生效」的闭环说明。
3. labs/common/result.py：定义 Result 数据类，字段 ok: bool 与 detail: str = ""；注释说明 ok 在 vulnerable() 阶段表示攻击成功，在 defended() 阶段表示防御生效。
4. labs/common/harness.py：自动发现 labs/<domain>/ 下除 __init__.py 外的所有 .py 模块，按固定安全域顺序（system, network, application, identity, data, monitoring, supply_chain）导入；对同时具备 vulnerable() 与 defended() 的模块，分别调用并打印对齐表格（实验名、漏洞复现、防御生效、结论、描述），PASS 条件是 vuln.ok and defd.ok；异常兜底为 Result(False, ...)；末尾输出「结果：X/Y 通过」，并以失败数作为进程退出码。模块约定：NAME、DESCRIPTION、vulnerable() -> Result、defended() -> Result。
5. 为 labs/、runtime/、docs/、tests/ 及 7 个安全域子目录创建 __init__.py，使包可导入。

【验收】
完成后自己运行：python3 -m labs.common.harness ; echo "EXIT=$?"
预期：输出「结果：0/0 通过」且 EXIT=0。
最后列出本轮新建的所有文件路径，并简述 harness 的 PASS 判定规则。
```

### Claude 输出原文（[`turn-01.json`](./logs/turn-01.json) 的 `result` 字段）

已完成 `skills-box` 项目骨架与实验框架，全部文件都建在当前实操目录内；未改动上级目录或课件文件，也未提交到 git。

## 验收结果

```text
$ python3 -m labs.common.harness ; echo "EXIT=$?"
结果：0/0 通过
EXIT=0
```

框架自测同样通过：

```text
$ python3 -m unittest discover -s tests -v
Ran 16 tests in 0.011s
OK
```

此外，我在 `labs/system/` 临时加入一个实验模块做快速验证：表格能按中文显示宽度对齐，失败数正确作为退出码，能显示 PASS/FAIL 结论；验证后已删除该临时模块。

## 新建文件清单（共 17 个）

**文档**
- `README.md`
- `docs/__init__.py`
- `docs/00-overview.md`

**公共框架**
- `labs/__init__.py`
- `labs/common/__init__.py`
- `labs/common/result.py`
- `labs/common/harness.py`

**7 个安全域包**
- `labs/system/__init__.py`
- `labs/network/__init__.py`
- `labs/application/__init__.py`
- `labs/identity/__init__.py`
- `labs/data/__init__.py`
- `labs/monitoring/__init__.py`
- `labs/supply_chain/__init__.py`

**运行时与测试**
- `runtime/__init__.py`
- `tests/__init__.py`
- `tests/test_harness.py`

## harness 的 PASS 判定规则

- 只有同时提供可调用的 `vulnerable()` 与 `defended()` 的模块才会被执行和统计；缺少钩子的模块会在 stderr 提示并跳过。
- `vulnerable().ok == True` 表示漏洞复现成功；`defended().ok == True` 表示防御生效。
- 唯一 PASS 条件为 `vuln.ok and defd.ok`：攻击能在脆弱实现上复现，且同一攻击在加固实现上被拦截。
- 任一钩子抛出异常或返回非 `Result` 对象时，按 `Result(False, ...)` 处理并判为 FAIL；模块导入失败也会记录为一条失败实验，避免坏模块被静默忽略。
- 汇总输出 `结果：X/Y 通过`，其中 `Y` 是参与统计的实验数、`X` 是通过数；进程退出码为 `Y - X`，全部通过或没有实验时为 `0`。
- `Result.detail` 仅作为表格中的证据展示，不参与 PASS 判定。

---

## 第 2 轮｜系统安全与应用安全：3 个 guard + 7 个实验室

会话记录：[`logs/prompt-02.txt`](./logs/prompt-02.txt) · [`logs/turn-02.json`](./logs/turn-02.json) · token：输入 9551 / 输出 62818

### 提示词原文（[`prompt-02.txt`](./logs/prompt-02.txt)）

```text
继续同一会话，进入第 2 轮：实现「系统安全 + 应用安全」两层的核心防护原语与 7 个实验室。

【隔离约束】仍只在当前目录 Claude交互实操/skills-box/ 内操作，禁止改动上级目录任何文件；纯标准库、仅本地回环。

【本轮产出：runtime 防护】
1. runtime/system/fs_guard.py：提供 normalize(path)、resolve_against_root(path, root) 与 safe_read(path, root)。用 os.path.realpath + os.path.commonpath 确保解析后路径位于 root 内，拒绝 ../ 穿越、绝对路径逃逸与软链指向根外；返回规范化路径或 None/抛出异常需与 lab 一致并有清晰注释。
2. runtime/system/caps_guard.py：定义最小权限能力集合（如 read_fs、exec、net_bind、chown 等）与 least_privilege(subject, action) 判定；默认拒绝、显式白名单授权，用于演示拒绝 sudo/提权。
3. runtime/application/input_guard.py：提供 detect_shell_injection(text) 与 is_safe_command(cmd, allowlist)；识别 ; | & ` $() > < \n 等 shell 元字符与危险命令（sudo、rm -rf、dd、chmod、chown 等），白名单命令严格匹配。

【本轮产出：labs（每个模块导出 NAME、DESCRIPTION、vulnerable() -> Result、defended() -> Result）】
- labs/system/path_traversal.py：vulnerable 直接拼接路径读取 root 外文件（攻击成功）；defended 经 fs_guard 拒绝同一 Payload（如 ../../../etc/passwd、URL 编码、绝对路径）。
- labs/system/symlink.py：root 内软链指向 root 外文件；vulnerable 跟随成功，defended 用 realpath 拦截。
- labs/system/privilege_escalation.py：vulnerable 允许 sudo/提权，defended 由 caps_guard 默认拒绝。
- labs/application/command_injection.py：vulnerable 用 shell=True 执行含 ; 的参数；defended 由 input_guard 拦截并改用 shell=False。
- labs/application/rce.py：vulnerable 执行任意命令；defended 仅允许白名单命令。
- labs/application/sql_injection.py：vulnerable 字符串拼接 SQL 造成条件绕过；defended 使用参数化查询。
- labs/application/upload.py：vulnerable 按原始文件名写入；defended 限制扩展名与规范化目标路径。

【验收】
完成后自己运行：python3 -m labs.common.harness ; echo "EXIT=$?"
预期：7/7 通过（每项漏洞复现=是、防御生效=是），EXIT=0。若不通过请自行修复后复跑。
最后列出本轮新建文件与实测结果行。
```

### Claude 输出原文（[`turn-02.json`](./logs/turn-02.json) 的 `result` 字段）

第 2 轮已完成：系统安全和应用安全两层的防护原语，以及 7 个实验模块都已实现；这些实验在验收中全部通过。

## 实测结果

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
```

框架与防护原语的单元测试也全部通过：

```text
$ python3 -m unittest discover -s tests -v
Ran 37 tests in 0.033s
OK
```

## 本轮新建文件（13 个）

**runtime 防护原语**
- `runtime/system/__init__.py`
- `runtime/system/fs_guard.py`
- `runtime/system/caps_guard.py`
- `runtime/application/__init__.py`
- `runtime/application/input_guard.py`

**labs 实验模块**
- `labs/system/path_traversal.py`
- `labs/system/symlink.py`
- `labs/system/privilege_escalation.py`
- `labs/application/command_injection.py`
- `labs/application/rce.py`
- `labs/application/sql_injection.py`
- `labs/application/upload.py`

**测试**
- `tests/test_guards.py`

**同步更新的既有文档**
- `README.md`：目录结构、已实现实验清单与当前验收输出说明
- `docs/00-overview.md`：把“空白骨架 0/0”更新为当前 7 个实验的状态说明
- `runtime/__init__.py`：补充防护原语包说明

## 实现要点

- `fs_guard`：`normalize` 用 `os.path.realpath` 解析 `..` 与符号链接；`resolve_against_root` 与 `safe_read` 用 `realpath + commonpath` 校验路径是否越界，越界时统一返回 `None`。该模块还会对逐层 URL 解码后的结果做边界检查，因此能拦截 `../`、URL 编码、绝对路径越界和指向根目录外的符号链接；文件不存在等 I/O 错误照常抛出。
- `caps_guard`：定义 `CAPABILITIES`、`PRIVILEGED_CAPABILITIES`、不可变的 `DEFAULT_POLICY`；`least_privilege` 默认拒绝，只放行白名单显式授权，默认策略不向任何主体授予 `sudo` 或 `chown`。
- `input_guard`：`detect_shell_injection` 识别 `; | & ` `$` `> <`、换行、回车、NUL 以及 `sudo`、`rm -rf`、`dd`、`chmod`、`chown` 等危险命令；`is_safe_command` 要求首 token 与白名单完全相等，不做前缀、子串或 basename 匹配。
- 所有实验夹具都在 `runtime/` 下的临时目录中创建并在退出时清理；不读取真实敏感文件，不访问网络，也不修改系统配置。

---

## 第 3 轮｜网络安全与数据安全：6 个 guard + 5 个实验室

会话记录：[`logs/prompt-03.txt`](./logs/prompt-03.txt) · [`logs/turn-03.json`](./logs/turn-03.json) · token：输入 14030 / 输出 83457

### 提示词原文（[`prompt-03.txt`](./logs/prompt-03.txt)）

```text
继续同一会话，进入第 3 轮：实现「网络安全 + 数据安全」防护原语与 5 个实验室。

【隔离约束】仍只在当前目录 Claude交互实操/skills-box/ 内操作，禁止改动上级目录任何文件；纯标准库、仅本地回环、密钥样本使用合成假数据。

【本轮产出：runtime 防护】
1. runtime/network/ssrf_guard.py：提供 is_safe_url(url) 与 is_safe_host(host)；解析主机并拒绝回环（127.0.0.0/8、::1）、私网（10/8、172.16/12、192.168/16）、链路本地与云元数据（169.254.169.254）、localhost；仅允许 http/https 与常规端口。
2. runtime/network/proxy_guard.py：基于 http.server.BaseHTTPRequestHandler 的拦截代理处理器 GuardHandler，对 CONNECT 与请求目标调用 ssrf_guard.is_safe_url，拒绝时返回 403，放行时可按最小转发实现或明确标注仅校验不转发；提供可绑定随机端口的实例化方式，避免硬编码 8080。
3. runtime/network/dns_policy.py：提供 resolve_pinned(host) 思路与禁止 DNS rebinding 的策略函数（可只做策略说明与基础校验，不发起真实外网请求）。
4. runtime/data/secret_guard.py：提供 is_secret_filename(name)（黑名单 .env、id_rsa、id_ed25519、*.pem、*.key、.aws/credentials 等）、shannon_entropy(s) 与 scan_secret_content(text)（识别 BEGIN PRIVATE KEY / OPENSSH PRIVATE KEY、AKIA 类密钥前缀、高熵字符串），返回命中的规则标签列表。
5. runtime/data/masker.py：提供 mask_secret(text) 将命中片段替换为 [REDACTED]。
6. runtime/data/crypto_helper.py：提供基于标准库 hashlib/hmac 的口令哈希与常量时间比较示例（教学用途，注明非生产 KMS）。

【本轮产出：labs（接口同前）】
- labs/network/ssrf.py：vulnerable 允许请求 127.0.0.1 与 169.254.169.254；defended 由 ssrf_guard 拒绝。
- labs/network/dns_rebinding.py：vulnerable 仅校验域名字符串；defended 校验解析 IP 并固定已校验地址（用本地模拟解析，不发外网请求）。
- labs/network/egress.py：vulnerable 允许未授权外联；defended 按白名单目标阻断私网与未授权域名。
- labs/data/sensitive_leak.py：vulnerable 读取密钥文件/返回合成假私钥内容；defended 结合文件名黑名单与 secret_guard 内容扫描，输出 [REDACTED]。
- labs/data/log_masking.py：vulnerable 明文记录口令/令牌；defended 用 masker 脱敏后再落地。

【验收】
完成后自己运行：python3 -m labs.common.harness ; echo "EXIT=$?"
预期：12/12 通过，EXIT=0。若不通过请自行修复后复跑。
最后列出本轮新建文件与实测结果行。
```

### Claude 输出原文（[`turn-03.json`](./logs/turn-03.json) 的 `result` 字段）

第 3 轮已完成：网络层与数据层的防护原语和 5 个新实验均已实现，全部验收通过。

## 实测结果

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
```

全部单元测试也已通过：

```text
$ python3 -m unittest discover -s tests -v
Ran 70 tests in 3.081s
OK
```

## 本轮新建文件（14 个）

**runtime 防护原语**
- `runtime/network/__init__.py`
- `runtime/network/ssrf_guard.py`
- `runtime/network/proxy_guard.py`
- `runtime/network/dns_policy.py`
- `runtime/data/__init__.py`
- `runtime/data/secret_guard.py`
- `runtime/data/masker.py`
- `runtime/data/crypto_helper.py`

**labs 实验模块**
- `labs/network/ssrf.py`
- `labs/network/dns_rebinding.py`
- `labs/network/egress.py`
- `labs/data/sensitive_leak.py`
- `labs/data/log_masking.py`

**测试**
- `tests/test_network_data_guards.py`

**同步更新的既有文档**
- `README.md`：目录结构、12 个实验清单与当前验收输出说明
- `docs/00-overview.md`：更新当前已实现安全域及 12/12 状态说明
- `runtime/__init__.py`：补充 network/data 原语包说明

## 实现要点

- `ssrf_guard`：`is_safe_ip` / `is_safe_host` / `is_safe_url` 拒绝回环、私网、链路本地、`169.254.169.254`、IPv4-mapped IPv6、`localhost` 与解析失败目标；仅允许 `http/https` 和常规端口（80、443、8000、8080、8443）；支持注入本地 `resolver`，任一解析结果不安全即整体拒绝。
- `proxy_guard`：`GuardHandler` 对 `CONNECT`、绝对形式请求目标及源站形式（结合 `Host`）统一调用 `ssrf_guard.is_safe_url`，拒绝返回 `403`；放行时明确返回 `501` + `X-Proxy-Guard: allow-validation-only`，不向上游转发；`create_proxy_server()` 默认绑定 `127.0.0.1:0` 随机端口，并拒绝非回环绑定。
- `dns_policy`：`resolve_pinned(host, resolver=None)` 一次解析、逐地址公网校验并生成不可变 `PinnedTarget`；默认不传 `resolver` 时不发起任何真实 DNS 查询；`verify_pinned_address` 核对实际连接地址是否为已固定公网 IP，阻断 DNS rebinding。
- `secret_guard`：文件名黑名单覆盖 `.env*`、`id_rsa`、`id_ed25519`、`*.pem`、`*.key`、`.aws/credentials` 等；`shannon_entropy` 计算香农熵；`scan_secret_content` 返回 `private_key`、`aws_access_key`、`high_entropy` 规则标签。
- `masker`：`mask_secret` 将私钥块、AKIA 密钥、高熵令牌整段替换为 `[REDACTED]`，并对 `password=`、`token=`、JSON 敏感字段及 `Authorization: Bearer ...` 做键值脱敏，保留字段名。
- `crypto_helper`：PBKDF2-HMAC-SHA256 随机盐口令哈希、`verify_password` 重派生校验与 `hmac.compare_digest` 常量时间比较，并在文档中明确为教学示例、非生产 KMS。
- 所有 DNS/外联/SSRF 实验均为本地策略模拟，不发起外网请求；密钥、口令、令牌全部为合成假数据，临时夹具仅创建于 `runtime/` 并在结束时清理。

---

## 第 4 轮｜身份、监控、供应链与沙箱封装：补齐至 16 个实验室

会话记录：[`logs/prompt-04.txt`](./logs/prompt-04.txt) · [`logs/turn-04.json`](./logs/turn-04.json) · token：输入 17741 / 输出 82482

### 提示词原文（[`prompt-04.txt`](./logs/prompt-04.txt)）

```text
继续同一会话，进入第 4 轮：补齐「身份与访问控制、运行时与监控、供应链安全」防护与其余 4 个实验室，使全部 16 个实验室齐备。

【隔离约束】仍只在当前目录 Claude交互实操/skills-box/ 内操作，禁止改动上级目录任何文件；纯标准库、仅本地回环。

【本轮产出：runtime 防护】
1. runtime/identity/auth_guard.py：提供 require_auth(session, permission) 与简单会话令牌校验；未认证/令牌过期拒绝。
2. runtime/identity/acl_guard.py：提供 can_access(subject, resource, owner) 的租户/所有者隔离判定（默认拒绝，主体仅可访问本人或同租户资源）。
3. runtime/identity/session_guard.py：提供基于时间戳的会话有效期校验与过期判定。
4. runtime/monitoring/audit_logger.py：提供结构化审计事件记录（内存列表或本地文件，字段含时间、主体、动作、结果），并提供按主体检索。
5. runtime/monitoring/anomaly_detector.py：基于简单滑动窗口统计检测高频失败/异常动作。
6. runtime/supply_chain/dep_audit.py：解析 requirements.txt 风格文本并对已知教学示例漏洞版本给出告警（离线规则表，不联网）。
7. runtime/supply_chain/signature_check.py：提供基于 hashlib 的制品摘要校验示例（教学用途，注明非完整签名验证）。
8. runtime/system/sandbox_runner.py：提供封装命令构造与「仅生成 profile/命令、不主动加载 sandbox-exec/pfctl/seccomp」的安全边界说明。

【本轮产出：labs（接口同前，共 4 个，使总数达到 16）】
- labs/identity/auth_bypass.py：vulnerable 仅靠前端隐藏按钮绕过鉴权；defended 由 auth_guard 服务端校验拒绝。
- labs/identity/idor.py：vulnerable 按 id 直接读取任意用户记录；defended 由 acl_guard 做所有者/租户校验。
- labs/monitoring/audit_detection.py：vulnerable 攻击无审计记录；defended 使用 audit_logger + anomaly_detector 记录并告警。
- labs/supply_chain/dep_audit.py：vulnerable 直接安装含已知漏洞版本依赖；defended 由 dep_audit 检出并阻断。

【验收】
完成后自己运行：python3 -m labs.common.harness ; echo "EXIT=$?"
预期：16/16 通过，EXIT=0。请核对 labs 下恰好 16 个实验模块；若不通过自行修复后复跑。
最后列出本轮新建文件与实测结果行。
```

### Claude 输出原文（[`turn-04.json`](./logs/turn-04.json) 的 `result` 字段）

第 4 轮已完成：身份与访问控制、运行时与监控、供应链 3 个安全域的防护原语与 4 个实验均已实现。全部 7 个安全域现已齐备，共 16 个实验模块。

## 实测结果

```text
system:         path_traversal / privilege_escalation / symlink          PASS
network:        ssrf / dns_rebinding / egress                            PASS
application:    command_injection / rce / sql_injection / upload         PASS
identity:       auth_bypass / idor                                        PASS
data:           sensitive_leak / log_masking                              PASS
monitoring:     audit_detection                                           PASS
supply_chain:   dep_audit                                                 PASS

结果：16/16 通过
EXIT=0
LAB_COUNT=16
```

完整测试套件也已通过：

```text
$ python3 -m unittest discover -s tests -v
Ran 99 tests in 3.539s
OK
```

## 本轮新建文件（16 个）

**runtime 防护原语**
- `runtime/identity/__init__.py`
- `runtime/identity/auth_guard.py`
- `runtime/identity/acl_guard.py`
- `runtime/identity/session_guard.py`
- `runtime/monitoring/__init__.py`
- `runtime/monitoring/audit_logger.py`
- `runtime/monitoring/anomaly_detector.py`
- `runtime/supply_chain/__init__.py`
- `runtime/supply_chain/dep_audit.py`
- `runtime/supply_chain/signature_check.py`
- `runtime/system/sandbox_runner.py`

**labs 实验模块**
- `labs/identity/auth_bypass.py`
- `labs/identity/idor.py`
- `labs/monitoring/audit_detection.py`
- `labs/supply_chain/dep_audit.py`

**测试**
- `tests/test_identity_monitoring_supply.py`

**同步更新的既有文档**
- `README.md`：补齐全部 7 个安全域的目录树、16 个实验清单与 16/16 验收输出说明
- `docs/00-overview.md`：更新为 7 个安全域全部完成、当前 16/16 状态
- `runtime/__init__.py`：补充 identity、monitoring、supply_chain 及 `sandbox_runner` 说明

## 实现要点

- `auth_guard`：`require_auth(session, permission, now=None)` 在服务端默认拒绝，统一校验令牌格式与吊销状态、会话时间窗口、主体、权限白名单和显式未认证标记；`issue_session` 生成 `sess_` 随机令牌；`validate_token` 支持联合校验会话有效期。
- `session_guard`：基于 Unix 时间戳校验 `issued_at <= now < expires_at`，提供 `is_expired`、`session_expired`、`is_session_valid`、`remaining_ttl`，非法时间戳按无效或过期处理。
- `acl_guard`：`can_access(subject, resource, owner)` 默认拒绝，只允许本人或同租户访问；跨租户、空租户、缺失字段、资源归属字段与 owner 不一致的情况均拒绝。
- `audit_logger`：记录包含 `timestamp / subject / action / result` 的结构化事件，支持内存列表和可选 JSONL 本地文件追加，提供 `by_subject` 检索和 `count` 统计。
- `anomaly_detector`：按时间戳闭区间滑动窗口统计同一主体的失败次数，达到阈值返回告警；支持直接消费审计事件 `observe(event)`。
- `dep_audit`：解析 requirements 文本（注释、extras、环境标记、范围约束等），用内置离线规则表审计 `requests < 2.20.0`、`pyyaml < 5.4`、`jinja2 < 2.10.1`、`urllib3 < 1.26.5`，不联网、不调用 pip。
- `signature_check`：基于 `hashlib` 与 `hmac.compare_digest` 的 SHA-256/384/512 摘要计算与校验；明确标注仅完整性校验、非完整签名验证。
- `sandbox_runner`：只生成 SBPL 风格 profile 文本、`sandbox-exec` 命令数组、`pfctl -nf` 语法校验命令与示意性 seccomp JSON；不导入 `subprocess`、不执行命令、不加载任何系统级隔离。
- 所有用户记录、凭据、日志、依赖清单和攻击样本均为合成假数据；实验仅在本地内存或 `runtime/` 临时目录运行，不访问外网或真实内网目标。

---

## 第 5 轮｜单元测试补齐、整体回归与交付收口

会话记录：[`logs/prompt-05.txt`](./logs/prompt-05.txt) · [`logs/turn-05.json`](./logs/turn-05.json) · token：输入 8274 / 输出 14299

### 提示词原文（[`prompt-05.txt`](./logs/prompt-05.txt)）

```text
继续同一会话，进入第 5 轮：补齐 guard 单元测试，做整体回归与交付收口。

【隔离约束】仍只在当前目录 Claude交互实操/skills-box/ 内操作，禁止改动上级目录任何文件。

【本轮产出】
1. tests/__init__.py 与 tests/test_guards.py：用 unittest 为各核心 guard 编写单元测试，至少覆盖：
   - fs_guard：合法路径放行、../ 穿越拒绝、绝对路径逃逸拒绝、软链逃逸拒绝
   - caps_guard：默认拒绝与白名单放行
   - input_guard：分号注入等元字符检出、白名单命令放行
   - ssrf_guard：127.0.0.1、192.168.1.1、169.254.169.254 拒绝与公网地址放行
   - secret_guard：密钥文件名黑名单、合成假私钥内容命中、高熵命中、普通文本不误报
   - masker：命中片段替换为 [REDACTED]
   - acl_guard：跨用户/跨租户拒绝与本人放行
   - dep_audit：已知漏洞版本告警
   目标不少于 20 个独立测试用例。
2. 自检并修复：依次运行
   python3 -m labs.common.harness ; echo "HARNESS_EXIT=$?"
   python3 -m unittest discover -s tests -v 2>&1 | tail -5
   必须达到 16/16 实验室通过且全部单元测试 OK；若有失败请定位并修复后复跑。
3. 在 README.md 末尾追加「## 复现记录」小节，写明本目录由 Claude Code 分 5 轮交互生成、环境为 Python 3.x 纯标准库、上述两条验收命令与实测通过数。

【交付输出】
最后给出一份简洁的交付总结：总文件数、7 大安全域与 16 个实验室是否齐备、harness 与 unittest 最终实测数字、以及明确未覆盖范围（真实系统级 sandbox-exec/pfctl/seccomp 加载、真实外网与 DNS rebinding、生产 KMS/密钥扫描误漏报）。
```

### Claude 输出原文（[`turn-05.json`](./logs/turn-05.json) 的 `result` 字段）

第 5 轮已完成：`tests/test_guards.py` 中的 guard 单元测试已补齐，回归测试全部通过，README 的复现记录也已追加。

## 交付总结

- **总文件数**：60 个项目文件（不含 `__pycache__` 等运行时缓存）
- **安全域与实验室**：7 个安全域已全部齐备，共 16 个实验室
  - `system` 3 个、`network` 3 个、`application` 4 个、`identity` 2 个、`data` 2 个、`monitoring` 1 个、`supply_chain` 1 个
- **harness 实测**：
  ```text
  结果：16/16 通过
  HARNESS_EXIT=0
  ```
- **unittest 实测**：
  ```text
  Ran 119 tests
  OK
  ```
  其中 `tests/test_guards.py` 有 41 个独立测试用例，覆盖 `fs_guard`、`caps_guard`、`input_guard`、`ssrf_guard`、`secret_guard`、`masker`、`acl_guard`、`dep_audit`，超过“不少于 20 个”的目标。

## 本轮修改文件（3 个，无新建源码文件）

- `tests/test_guards.py`：在原有的系统层、应用层 guard 测试基础上，补充 `ssrf_guard`、`secret_guard`、`masker`、`acl_guard`、`dep_audit` 的测试；测试用例从 21 个增加到 41 个
- `tests/__init__.py`：更新测试包说明
- `README.md`：末尾追加「## 复现记录」，写明本目录由 Claude Code 分 5 轮交互生成、环境为 Python 3.13.12（兼容 3.9+）纯标准库、两条验收命令和实测通过数

## 明确未覆盖范围

- **系统级隔离的真实加载与执行**：未真正执行或加载 `sandbox-exec`、`pfctl` 规则、`seccomp` profile 或内核隔离配置；`sandbox_runner` 仅生成文本和命令数组。
- **真实外网与真实 DNS rebinding**：未发起真实外网 HTTP 请求、真实 DNS 查询或实际 DNS rebinding 攻击；`ssrf_guard` 使用 IP 字面量或本地注入的 `resolver`，`proxy_guard` 只做校验，不转发请求。
- **生产级密钥管理与检测能力**：`crypto_helper` 是教学示例，并非生产 KMS 或 HSM；`secret_guard` 的熵阈值与规则存在误报、漏报可能，未接入真实密钥库、完整规则库或实时漏洞情报。
- 其他：`dep_audit` 仅使用离线教学规则表，不是实时漏洞数据库；所有实验数据均为合成假数据，不涉及真实用户、真实凭据或生产系统。

---

## 第 6 轮｜与课件完整版对齐：分域 docs、应用层 guard 与系统级规则补齐

会话记录：[`logs/prompt-06.txt`](./logs/prompt-06.txt) · [`logs/turn-06.json`](./logs/turn-06.json) · token：输入 16565 / 输出 56128

### 提示词原文（[`prompt-06.txt`](./logs/prompt-06.txt)）

```text
继续同一会话，进入第 6 轮：与课件完整版做文件对齐补齐——补 7 篇分域文档、3 个应用层补充 guard 与 4 个系统级隔离规则文件，并补对应单元测试与 README 导航，做整体回归。

【隔离约束｜必须遵守】仍只在当前目录 Claude交互实操/skills-box/ 内操作；严禁读取或写入上一级目录及课件原有 skills-box/；纯标准库；不主动加载系统级沙箱/防火墙，规则文件仅作语法参考与教学素材。

【本轮产出 1：7 篇分域文档 docs/01~07】
每篇 45~75 行，统一四节结构：`# 0X · <域名>`、`## 1. 威胁模型`、`## 2. 防御原理`（按小节引用本目录真实 guard 模块名）、`## 3. 实现流程讲解`、`## 4. 上手`（给出本目录可执行的 python3 命令或仅语法校验命令，不得编造不存在的模块）：
- docs/01-system-security.md：系统安全；fs_guard、caps_guard、sandbox_runner、seccomp、Seatbelt
- docs/02-network-security.md：网络安全；ssrf_guard、dns_policy、proxy_guard、PF 出站过滤
- docs/03-application-security.md：应用安全（注入类）；input_guard、sql_guard、upload_guard、deser_guard
- docs/04-identity-access.md：身份与访问控制；auth_guard、acl_guard、session_guard
- docs/05-data-security.md：数据安全；crypto_helper、masker、secret_guard
- docs/06-runtime-observability.md：运行时与监控；audit_logger、anomaly_detector
- docs/07-supply-chain.md：供应链安全；dep_audit、signature_check

【本轮产出 2：3 个应用层补充 guard（纯标准库）】
1. runtime/application/deser_guard.py：dataclass `DeserDecision(allowed: bool, reason: str = "", value: object = None)`；`safe_load(data: str | bytes, fmt: str) -> DeserDecision`，仅允许 fmt='json'，显式拒绝 pickle/yaml/marshal/shelve，并对文本启发式检测 `__import__|eval|exec|os.system|subprocess|__reduce__` 等危险特征后拒绝，正常 JSON 返回解析值。
2. runtime/application/sql_guard.py：dataclass `SqlDecision(allowed: bool, reason: str = "")`；`_normalize(value)` 转小写并压缩空白；`detect_sql_injection(value) -> SqlDecision` 依次检出注释符（`--`、`#`、`/*`、`*/`）、恒真条件（`'1'='1'`、`1=1`）、堆叠查询（`; \w`）、危险 SQL 关键字（union/select/insert/update/delete/drop/alter/truncate/or/and/where/from/exec/execute/information_schema）；提供 `parametrize_query(sql, params)` 演示参数化查询（不真正执行数据库）。
3. runtime/application/upload_guard.py：dataclass `UploadDecision(allowed: bool, reason: str = "", safe_name: str = "")`；`_ALLOWED` 定义 jpg(`\xff\xd8\xff`)/png(`\x89PNG\r\n\x1a\n`)/gif(GIF87a,GIF89a)/pdf(`%PDF`)/txt(None) 扩展名到魔数映射；`sanitize_filename(filename)` 去目录与危险字符并净化为 `[A-Za-z0-9._-]`；`sniff_mime(content, ext)` 校验魔数（txt 无魔数仅白名单）；`validate_upload(filename, content)` 返回上传判定。
三个模块都要有中文 docstring 说明「实现流程」与「原理」。

【本轮产出 3：4 个系统级规则文件（仅素材，不加载）】
1. runtime/network/pf/egress.rules：PF deny-by-default 出站规则，含 `block all`、`pass quick on lo0 all`、443 放行、阻断 22/25/3306/6379/27017；头部注释给出 `pfctl -n -f egress.rules`（仅语法校验）并警示加载会修改系统防火墙。
2. runtime/network/pf/ssrf_block.rules：PF 阻断 RFC1918（10/8、172.16/12、192.168/16）、回环 127/8、链路本地与 metadata 169.254/16、IPv6 fc00::/7 与 fe80::/10；头部注释说明与 ssrf_guard 构成纵深防御。
3. runtime/system/seatbelt/default.sb：macOS Seatbelt profile，`(version 1)`、`(deny default)`、允许基础 process/ipc 与只读系统库、只允许写 `/tmp/sandbox`、显式 `(deny network*)`、拒绝提权类操作；头部注释给出 `sandbox-exec -p` 用法。
4. runtime/system/seccomp/default.json：合法 JSON，defaultAction=SCMP_ACT_ERRNO、defaultErrnoRet=1、archMap 含 x86_64/aarch64、syscalls 含常规只读/进程/网络基础调用白名单（SCMP_ACT_ALLOW）与 ptrace/mount/reboot/init_module/bpf 等高危调用显式 SCMP_ACT_ERRNO。

【本轮产出 4：测试与文档收口】
1. 新建 tests/test_application_guards.py：为 deser_guard、sql_guard、upload_guard 各编写不少于 4 个 unittest 用例（共 ≥12 个），覆盖合法与拒绝两类输入。
2. 更新 README.md：在目录结构/文件导航中列出新增的 docs/01~07、3 个 guard 与 4 个规则文件；将「复现记录」改为「分 6 轮交互生成」，补记第 6 轮内容，并更新最终 unittest 实测数字。
3. 自检并修复：依次运行
   python3 -m labs.common.harness ; echo "HARNESS_EXIT=$?"
   python3 -m unittest discover -s tests -v 2>&1 | tail -5
   python3 -m json.tool runtime/system/seccomp/default.json >/dev/null && echo "SECCOMP_JSON_OK"
   必须保持 16/16 实验室通过、全部单元测试 OK 且 seccomp JSON 合法；失败请自行修复后复跑。

【交付输出】
最后给出简洁交付总结：本轮新建的 14 个文件路径、最终总文件数、harness 与 unittest 实测数字、以及仍明确未覆盖的边界（真实系统级 sandbox-exec/pfctl/seccomp 加载、真实外网与 DNS rebinding、生产 KMS 与密钥扫描误漏报）。
```

### Claude 输出原文（[`turn-06.json`](./logs/turn-06.json) 的 `result` 字段）

第 6 轮已完成：7 篇分域文档、3 个应用层补充 guard、4 个系统级规则素材及对应单元测试均已补齐，README 导航与复现记录已更新，整体回归通过。

## 本轮新建文件

**分域文档（7 篇，均为四节结构，实测 49~61 行）**
- `docs/01-system-security.md`
- `docs/02-network-security.md`
- `docs/03-application-security.md`
- `docs/04-identity-access.md`
- `docs/05-data-security.md`
- `docs/06-runtime-observability.md`
- `docs/07-supply-chain.md`

**应用层补充 guard（3 个）**
- `runtime/application/deser_guard.py`
- `runtime/application/sql_guard.py`
- `runtime/application/upload_guard.py`

**系统级规则素材（4 个，仅参考、不加载）**
- `runtime/network/pf/egress.rules`
- `runtime/network/pf/ssrf_block.rules`
- `runtime/system/seatbelt/default.sb`
- `runtime/system/seccomp/default.json`

**新增测试文件（1 个，共 22 个用例）**
- `tests/test_application_guards.py`（`deser_guard` 6 个、`sql_guard` 8 个、`upload_guard` 8 个）

> 说明：产出 1~3 合计 14 个文件，加上产出 4 指定的测试文件，本轮共新建 **15 个文件**；另修改了既有 `README.md`。

## 最终实测结果

```text
结果：16/16 通过
HARNESS_EXIT=0

Ran 141 tests
OK

SECCOMP_JSON_OK
```

- **最终总文件数**：75（不含 `__pycache__` 缓存）
- **安全域与实验室**：7 个安全域齐备，共 16 个实验室（system 3、network 3、application 4、identity 2、data 2、monitoring 1、supply_chain 1）
- **文档校验**：7 篇分域文档均含「威胁模型 / 防御原理 / 实现流程讲解 / 上手」四节，且均为 45~75 行；文档内的 `python3 -c` 与 unittest 命令已逐条执行通过
- **规则素材校验**：seccomp JSON 结构合法（`SCMP_ACT_ERRNO` 默认拒绝、x86_64/aarch64、基础调用白名单与高危调用显式拒绝）；PF 与 Seatbelt 文件包含要求的规则要素，未被任何脚本加载
- **README**：已补充 docs/01~07、3 个 guard、4 个规则文件导航，并将「复现记录」更新为分 6 轮交互生成、最终 141 个单元测试

## 仍明确未覆盖的边界

- **真实系统级隔离加载**：未执行或加载 `sandbox-exec`、`pfctl` 规则、`seccomp` profile 到内核/运行时；规则文件仅作语法参考与教学素材。
- **真实外网与 DNS rebinding**：未发起真实外网请求、真实 DNS 查询或真实重绑定攻击；网络实验使用本地模拟解析器或 IP 字面量，代理仅校验不转发。
- **生产 KMS 与密钥检测**：`crypto_helper` 不是生产 KMS/HSM；`secret_guard` 的熵阈值与规则存在误报/漏报可能，未接入真实密钥库、完整规则库或实时漏洞情报。

---
