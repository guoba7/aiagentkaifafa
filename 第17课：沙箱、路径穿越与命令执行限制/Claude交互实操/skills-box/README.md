# skills-box：安全沙箱学习项目

`skills-box` 是第 17 课《沙箱、路径穿越与命令执行限制》的配套实操骨架。它把“纵深防御”拆成 7 个可独立实验、又按固定顺序汇总的安全域，并提供统一的 `Result` 契约与自动发现实验的 harness：

- 每个实验先用 `vulnerable()` **复现攻击成功**，再用 `defended()` **验证防御生效**；
- 只有两步都成立（`vuln.ok and defd.ok`），harness 才判定该实验 `PASS`；
- 全部基于 Python 3.9+ 标准库，不依赖第三方包，不触碰系统级隔离配置。

当前仓库已补齐全部 7 个安全域，共 16 个实验模块及对应防护原语；运行 harness 会得到 `结果：16/16 通过`。

## 纵深防御 7 层模型

纵深防御（Defense in Depth）假设任何单一控制都可能失效，因此在不同层次布置互补的控制点，让攻击者即使突破一层，仍会被下一层发现或阻断。本项目的 7 层与 `labs/` 下的 7 个安全域一一对应，harness 也按这个顺序执行：

| 顺序 | 层次 | 实验目录 | 主要风险 | 本项目关注的防御手段 |
| --- | --- | --- | --- | --- |
| 1 | 系统层 | `labs/system/` | 路径穿越、符号链接逃逸、越界读写、危险命令执行 | 路径规范化与根目录约束、最小权限、禁止解释执行 |
| 2 | 网络层 | `labs/network/` | 暴露面过大、SSRF、数据外传、慢速连接耗尽资源 | 仅监听 `127.0.0.1`、出站白名单、超时与限流 |
| 3 | 应用层 | `labs/application/` | 命令注入、参数注入、恶意文件名与输入 | 输入校验、参数数组传参、白名单、避免 `shell=True` |
| 4 | 身份与访问控制 | `labs/identity/` | 未授权访问、越权、弱认证、权限过大 | 认证、最小权限、角色/能力校验、默认拒绝 |
| 5 | 数据层 | `labs/data/` | 敏感信息泄漏、篡改、明文存储与日志泄露 | 数据最小化、脱敏、加密与完整性校验、密钥隔离 |
| 6 | 运行时与监控 | `labs/monitoring/` | 异常行为无法发现、资源耗尽、缺少审计 | 超时与资源上限、审计日志、异常检测、告警 |
| 7 | 供应链 | `labs/supply_chain/` | 恶意或有漏洞的依赖、依赖混淆、构建产物被替换 | 仅用标准库、锁定版本与哈希、SBOM、来源审查 |

七层不是可互相替代的选项：应用层做了输入校验，系统层仍要限制路径与权限；系统层限制了文件访问，网络层仍要只暴露回环并限制出站。更完整的分层说明与实验闭环见 [`docs/00-overview.md`](docs/00-overview.md)。

## 目录结构

```text
skills-box/
├── README.md
├── docs/
│   ├── __init__.py
│   ├── 00-overview.md          # 7 层总览与“先复现、再防御”闭环
│   ├── 01-system-security.md   # 系统安全：fs_guard / caps_guard / sandbox_runner / 规则素材
│   ├── 02-network-security.md  # 网络安全：ssrf_guard / dns_policy / proxy_guard / PF 规则
│   ├── 03-application-security.md  # 应用安全：input / sql / upload / deser_guard
│   ├── 04-identity-access.md   # 身份与访问控制：auth / acl / session_guard
│   ├── 05-data-security.md     # 数据安全：secret_guard / masker / crypto_helper
│   ├── 06-runtime-observability.md  # 运行时与监控：audit_logger / anomaly_detector
│   └── 07-supply-chain.md      # 供应链：dep_audit / signature_check
├── labs/
│   ├── __init__.py
│   ├── common/
│   │   ├── __init__.py
│   │   ├── result.py           # Result(ok: bool, detail: str = "")
│   │   └── harness.py          # 实验自动发现、执行、表格与退出码
│   ├── system/                 # 1. 系统层
│   │   ├── __init__.py
│   │   ├── path_traversal.py   # 路径穿越：直接拼接 vs fs_guard
│   │   ├── symlink.py          # 软链外指：跟随读取 vs realpath 拦截
│   │   └── privilege_escalation.py  # 提权：朴素放行 vs caps_guard
│   ├── network/                # 2. 网络层
│   │   ├── __init__.py
│   │   ├── ssrf.py             # SSRF：放行回环/元数据 vs ssrf_guard
│   │   ├── dns_rebinding.py    # DNS 重绑定：仅校验域名 vs 固定公网 IP
│   │   └── egress.py           # 出口控制：未授权外联 vs 白名单 + 公网校验
│   ├── application/            # 3. 应用层
│   │   ├── __init__.py
│   │   ├── command_injection.py # 命令注入：shell=True vs 拦截并 shell=False
│   │   ├── rce.py              # 任意命令执行 vs 白名单严格匹配
│   │   ├── sql_injection.py    # 拼接 SQL 条件绕过 vs 参数化查询
│   │   └── upload.py           # 原始文件名写入 vs 扩展名 + 路径规范化
│   ├── identity/               # 4. 身份与访问控制
│   │   ├── __init__.py
│   │   ├── auth_bypass.py      # 前端隐藏按钮绕过 vs auth_guard 服务端校验
│   │   └── idor.py             # 按 id 越权读取 vs acl_guard 所有者/同租户隔离
│   ├── data/                   # 5. 数据层
│   │   ├── __init__.py
│   │   ├── sensitive_leak.py   # 直接返回合成假私钥 vs 黑名单 + 扫描脱敏
│   │   └── log_masking.py      # 日志明文记录 vs masker 脱敏后落盘
│   ├── monitoring/             # 6. 运行时与监控
│   │   ├── __init__.py
│   │   └── audit_detection.py  # 攻击无审计无告警 vs 审计 + 滑动窗口告警
│   └── supply_chain/           # 7. 供应链
│       ├── __init__.py
│       └── dep_audit.py        # 直接接受漏洞版本安装 vs 离线依赖审计阻断
├── runtime/                    # 防护原语与实验运行时数据（唯一允许落盘的位置）
│   ├── __init__.py
│   ├── system/
│   │   ├── __init__.py
│   │   ├── fs_guard.py         # normalize / resolve_against_root / safe_read
│   │   ├── caps_guard.py       # 最小权限能力集合与 least_privilege
│   │   ├── sandbox_runner.py   # 仅生成 profile/命令，不加载系统级隔离
│   │   ├── seatbelt/
│   │   │   └── default.sb      # macOS Seatbelt 规则素材（仅参考，不加载）
│   │   └── seccomp/
│   │       └── default.json    # seccomp JSON 规则素材（仅参考，不加载）
│   ├── application/
│   │   ├── __init__.py
│   │   ├── input_guard.py      # detect_shell_injection / is_safe_command
│   │   ├── sql_guard.py        # detect_sql_injection / parametrize_query
│   │   ├── upload_guard.py     # sanitize_filename / sniff_mime / validate_upload
│   │   └── deser_guard.py      # safe_load：仅允许 JSON，拒绝 pickle/yaml 等
│   ├── network/
│   │   ├── __init__.py
│   │   ├── ssrf_guard.py       # is_safe_ip / is_safe_host / is_safe_url
│   │   ├── proxy_guard.py      # GuardHandler + create_proxy_server（随机回环端口）
│   │   ├── dns_policy.py       # resolve_pinned / verify_pinned_address
│   │   └── pf/
│   │       ├── egress.rules    # PF deny-by-default 出站过滤素材（仅语法参考）
│   │       └── ssrf_block.rules  # PF SSRF 内网网段阻断素材（仅语法参考）
│   ├── data/
│   │   ├── __init__.py
│   │   ├── secret_guard.py     # is_secret_filename / shannon_entropy / scan_secret_content
│   │   ├── masker.py           # mask_secret → [REDACTED]
│   │   └── crypto_helper.py    # PBKDF2 口令哈希 + 常量时间比较（教学示例）
│   ├── identity/
│   │   ├── __init__.py
│   │   ├── auth_guard.py       # require_auth / 会话令牌校验
│   │   ├── acl_guard.py        # can_access 租户/所有者隔离
│   │   └── session_guard.py    # 基于时间戳的有效期与过期判定
│   ├── monitoring/
│   │   ├── __init__.py
│   │   ├── audit_logger.py     # 结构化审计事件 + by_subject 检索
│   │   └── anomaly_detector.py # 滑动窗口高频失败检测
│   └── supply_chain/
│       ├── __init__.py
│       ├── dep_audit.py        # requirements 离线漏洞规则审计
│       └── signature_check.py  # hashlib 摘要校验（非完整签名验证）
└── tests/
    ├── __init__.py
    ├── test_harness.py         # 框架自测
    ├── test_guards.py          # 核心 guard 单元测试（8 类 guard）
    ├── test_network_data_guards.py  # 网络层/数据层防护原语自测
    ├── test_identity_monitoring_supply.py  # 身份/监控/供应链与 16 实验验收自测
    └── test_application_guards.py  # 应用层补充 guard 自测（deser/sql/upload）
```

后续新增的实验文件会被 harness 自动发现，无需手动注册。

### 分域文档导航

- [docs/00-overview.md](docs/00-overview.md)：7 层纵深防御总览与“先复现、再防御”闭环
- [docs/01-system-security.md](docs/01-system-security.md)：系统安全
- [docs/02-network-security.md](docs/02-network-security.md)：网络安全（含 PF 规则素材说明）
- [docs/03-application-security.md](docs/03-application-security.md)：应用安全（注入类）
- [docs/04-identity-access.md](docs/04-identity-access.md)：身份与访问控制
- [docs/05-data-security.md](docs/05-data-security.md)：数据安全
- [docs/06-runtime-observability.md](docs/06-runtime-observability.md)：运行时与监控
- [docs/07-supply-chain.md](docs/07-supply-chain.md)：供应链安全

> 规则文件（`runtime/network/pf/*.rules`、`runtime/system/seatbelt/default.sb`、`runtime/system/seccomp/default.json`）仅作语法参考与教学素材，不被任何实验室或脚本主动加载。

## 快速上手

在 `skills-box/` 目录下执行（以下命令在 macOS / Linux 终端中验证）：

```bash
# 1. 运行全部实验并查看汇总
python3 -m labs.common.harness

# 2. 查看逐实验退出码（失败实验数；全部通过或没有实验时为 0）
python3 -m labs.common.harness ; echo "EXIT=$?"

# 3. 运行框架自测
python3 -m unittest discover -s tests -v
```

当前已补齐全部 7 个安全域共 16 个实验（系统层 3、网络层 3、应用层 4、身份与访问控制 2、数据层 2、运行时与监控 1、供应链 1），第 2 步表格之后的汇总行为：

```text
结果：16/16 通过
EXIT=0
```

### 当前已实现实验

| 安全域 | 实验文件 | 加固使用的原语 |
| --- | --- | --- |
| 系统层 | `labs/system/path_traversal.py` | `runtime.system.fs_guard` |
| 系统层 | `labs/system/symlink.py` | `runtime.system.fs_guard` |
| 系统层 | `labs/system/privilege_escalation.py` | `runtime.system.caps_guard` |
| 网络层 | `labs/network/ssrf.py` | `runtime.network.ssrf_guard` |
| 网络层 | `labs/network/dns_rebinding.py` | `runtime.network.dns_policy` |
| 网络层 | `labs/network/egress.py` | `runtime.network.ssrf_guard` + 域名白名单 |
| 应用层 | `labs/application/command_injection.py` | `runtime.application.input_guard` + `shell=False` |
| 应用层 | `labs/application/rce.py` | `runtime.application.input_guard.is_safe_command` |
| 应用层 | `labs/application/sql_injection.py` | `sqlite3` 参数化查询 |
| 应用层 | `labs/application/upload.py` | 扩展名白名单 + `runtime.system.fs_guard` |
| 身份与访问控制 | `labs/identity/auth_bypass.py` | `runtime.identity.auth_guard` + `session_guard` |
| 身份与访问控制 | `labs/identity/idor.py` | `runtime.identity.acl_guard` |
| 数据层 | `labs/data/sensitive_leak.py` | `runtime.data.secret_guard` + `masker` |
| 数据层 | `labs/data/log_masking.py` | `runtime.data.masker` |
| 运行时与监控 | `labs/monitoring/audit_detection.py` | `runtime.monitoring.audit_logger` + `anomaly_detector` |
| 供应链 | `labs/supply_chain/dep_audit.py` | `runtime.supply_chain.dep_audit` |

所有实验夹具均在 `runtime/` 下的临时目录中创建并在结束时清理，不读取真实系统敏感文件、不执行破坏性命令、不访问外网或真实内网目标；DNS 相关实验均使用本地模拟解析器，密钥/口令/令牌/用户记录样本全部为合成假数据。`runtime.network.proxy_guard` 仅在 `127.0.0.1` 的随机空闲端口做本地回环测试，且只校验不转发；`runtime.system.sandbox_runner` 只生成 profile 文本与命令数组，不执行、不加载 `sandbox-exec` / `pfctl` / `seccomp`。

## 实验模块约定

在每个安全域目录新增一个 `.py` 文件即可。约定如下：

```python
# labs/application/command_injection.py
from labs.common.result import Result

NAME = "command_injection"
DESCRIPTION = "shell=True 执行含 ; 的参数 vs input_guard 拦截并改用 shell=False"


def vulnerable() -> Result:
    # 在脆弱实现上发起攻击：返回 Result(True, 证据) 表示攻击成功（漏洞复现）
    ...


def defended() -> Result:
    # 在加固实现上发起同样的攻击：返回 Result(True, 证据) 表示防御生效
    ...
```

- **自动发现**：harness 扫描 `labs/<domain>/` 下除 `__init__.py` 外的全部 `.py` 文件，忽略子目录；域之间按 `system → network → application → identity → data → monitoring → supply_chain` 的固定顺序，域内按文件名排序后导入。
- **计入统计**：只有同时提供可调用的 `vulnerable()` 与 `defended()` 的模块才会执行并打印；缺少任一钩子的模块会被跳过并在 stderr 提示，不计入总数。
- **异常兜底**：钩子抛出异常或返回非 `Result` 对象时，按 `Result(False, ...)` 记录；模块导入失败也会显示为一条失败实验，避免坏掉的实验被静默忽略。
- **PASS 判定**：`vuln.ok and defd.ok`。`vulnerable()` 的 `ok=True` 表示**攻击复现成功**，`defended()` 的 `ok=True` 表示**防御生效**；两者缺一不可（详见 `docs/00-overview.md` 的真值表）。
- **输出与退出码**：表格列为“实验名、漏洞复现、防御生效、结论、描述”，状态单元格会附带 `Result.detail` 作为证据；末尾固定输出 `结果：X/Y 通过`，进程退出码为失败数 `Y - X`。

## 环境依赖

- Python **3.9 及以上**（使用 `dataclasses`、`importlib`、`pathlib`、`unicodedata`、`unittest` 等标准库）。
- **零第三方依赖**：不需要 `pip install`，不创建虚拟环境也可直接运行。
- 无需管理员权限；`pfctl` 等系统命令不是运行骨架与测试的前置条件。

## 安全边界（必须遵守）

1. **只在当前项目目录内操作**：所有实验代码、临时文件、日志与运行时数据都留在 `skills-box/` 内（运行时数据统一写入 `runtime/`）；不写入上一级目录、课件目录或其他系统路径，不修改系统防火墙、路由、DNS 或沙箱配置。
2. **仅回环通信**：任何本地靶机、HTTP 服务或 socket 只能绑定 `127.0.0.1`，禁止绑定 `0.0.0.0`、`::` 或对外网、真实第三方目标发起请求。
3. **`pfctl` 只做语法校验**：后续课程若涉及 macOS `pfctl`，只允许使用 `-n` / `-nf` 对规则文件做解析校验；**绝不**使用 `-f` 加载规则到内核、**绝不**使用 `-e` 启用 pf 或修改系统防火墙状态。`pfctl` 仅作为规则文本的语法检查器，不作为本项目运行时依赖。
4. **不主动加载系统级隔离**：不调用 `sandbox-exec`、`chroot`、Linux namespaces、`seccomp`、AppArmor、容器特权模式或任何需要特权的隔离机制；本项目用普通 Python 进程与受控路径模拟隔离边界，安全效果仅用于教学对比。
5. **不接触真实敏感数据**：示例中的密钥、令牌、口令、个人信息均为虚构值，不读取本机真实凭据文件。
6. **仅使用标准库**：不引入第三方依赖，不执行远程安装脚本，保证实验可审计、可复现。

> 说明：本项目是教学沙箱，不是生产级安全隔离方案；任何示例代码都不得直接用于生产环境。

## 复现记录

- **生成方式**：本目录（`Claude交互实操/skills-box/`）由 **Claude Code** 在同一会话中分 **6 轮交互**生成与迭代：
  1. 第 1 轮：项目骨架、`Result` 契约、harness 与 7 个安全域包；
  2. 第 2 轮：系统安全 + 应用安全防护原语与 7 个实验室；
  3. 第 3 轮：网络安全 + 数据安全防护原语与 5 个实验室；
  4. 第 4 轮：身份与访问控制、运行时与监控、供应链防护原语与 4 个实验室（实验室总数达到 16）；
  5. 第 5 轮：补齐核心 guard 单元测试、整体回归与交付收口；
  6. 第 6 轮：补齐 `docs/01~07` 七篇分域文档、`deser_guard` / `sql_guard` / `upload_guard` 三个应用层补充 guard、`runtime/network/pf/*.rules` 与 Seatbelt/seccomp 四份规则素材、`tests/test_application_guards.py`，更新 README 导航并完成整体回归。
- **运行环境**：Python 3.13.12（代码兼容 Python 3.9+），**纯标准库**，无任何第三方依赖；仅本地回环，所有密钥/口令/令牌/用户记录/依赖清单均为合成假数据，不主动加载系统级隔离。
- **验收命令与实测结果**（在当前 `skills-box/` 目录下执行）：

```bash
python3 -m labs.common.harness ; echo "HARNESS_EXIT=$?"
```

实测输出末尾：`结果：16/16 通过`，`HARNESS_EXIT=0`（16 个实验室全部 PASS）。

```bash
python3 -m unittest discover -s tests -v 2>&1 | tail -5
```

实测：`Ran 141 tests`，`OK`（全部通过）。其中 `tests/test_guards.py` 含 41 个独立核心 guard 单元测试（`fs_guard`、`caps_guard`、`input_guard`、`ssrf_guard`、`secret_guard`、`masker`、`acl_guard`、`dep_audit`），`tests/test_application_guards.py` 含 22 个用例（`deser_guard`、`sql_guard`、`upload_guard`）。

```bash
python3 -m json.tool runtime/system/seccomp/default.json >/dev/null && echo "SECCOMP_JSON_OK"
```

实测：`SECCOMP_JSON_OK`（seccomp JSON 规则素材合法；所有规则文件仅作素材，不被任何实验室或脚本加载）。
- **交付状态**：7 个安全域、16 个实验室、7 篇分域文档、3 个应用层补充 guard 与 4 份规则素材齐备；harness 16/16 通过，全部 141 个单元测试通过，seccomp JSON 合法。
