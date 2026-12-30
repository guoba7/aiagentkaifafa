# Security Sandbox 安全沙箱实践

一个**可运行**的安全沙箱学习与实战项目，覆盖 7 大安全域、16 个实践实验室。
每个实验室遵循同一套闭环：**先起漏洞靶机演示攻击成功，再加载防御层断言攻击被拦截**。

## 为什么是「纵深防御」分层模型

单一层的防护（比如只做系统隔离、只做网络过滤）都存在盲区。
本项目按 **Defense in Depth（纵深防御）** 思想组织，从下到上覆盖 7 层：

| 层 | 安全域 | 拦截·校验机制 | 实验室 |
|---|---|---|---|
| 1 | 系统安全 | sandbox-exec / namespace / seccomp / fs_guard / caps_guard | 路径穿越、软链攻击、提权 |
| 2 | 网络安全 | pf / ssrf_guard / dns_policy / proxy_guard | SSRF、DNS rebinding、未授权外联 |
| 3 | 应用安全 | input_guard / sql_guard / upload_guard / deser_guard | 命令注入、SQL 注入、RCE、文件上传 |
| 4 | 身份与访问控制 | auth_guard / acl_guard / session_guard | 越权 IDOR、认证绕过 |
| 5 | 数据安全 | crypto_helper / masker / secret_guard | 敏感信息泄露、日志脱敏 |
| 6 | 运行时与监控 | audit_logger / anomaly_detector | 审计追踪与异常检测 |
| 7 | 供应链安全 | dep_audit / signature_check | 依赖漏洞审计 |

## 目录结构

```
skills-sandbox/
├── README.md                 # 本文件
├── docs/                     # 知识点文档（00 总览 ~ 07 供应链）
├── runtime/                  # 拦截·校验实现（按安全域分目录）
│   ├── system/               #   系统层：seccomp/seatbelt/fs_guard/caps_guard/runner
│   ├── network/              #   网络层：ssrf_guard/dns_policy/proxy_guard/pf 规则
│   ├── application/          #   应用层：input/sql/upload/deser guard
│   ├── identity/             #   身份层：auth/acl/session guard
│   ├── data/                 #   数据层：crypto/masker/secret guard
│   ├── monitoring/           #   监控层：audit_logger/anomaly_detector
│   └── supply_chain/         #   供应链层：dep_audit/signature_check
├── labs/                     # 16 个实验室（靶机 + 防御）
│   ├── common/harness.py     #   实验框架
│   ├── system/ network/ application/ identity/ data/ monitoring/ supply_chain/
└── tests/test_guards.py      # 各 guard 拦截正确性单测
```

## 快速上手

```bash
# 1. 运行全部 16 个实验室（演示「攻击成功 → 拦截生效」）
python3 -m labs.common.harness

# 2. 运行单元测试（校验各 guard 拦截逻辑正确性）
python3 -m unittest discover -s tests -v

# 3. 阅读知识点文档
#    从 docs/00-overview.md 开始，逐层深入
```

## 环境依赖

- **Python 3.8+**（拦截器/靶机均为纯标准库实现，无第三方依赖）
- **Docker**（可选，用于 `seccomp` 系统调用过滤的跨平台隔离演示）
- **macOS**（可选，`sandbox-exec`/Seatbelt 与 `pfctl` 的宿主隔离演示）

## 安全边界（重要）

- 本项目所有「漏洞靶机」**只监听本地回环 `127.0.0.1`**，绝不对外暴露。
- `pfctl` 规则**默认只做语法校验**（`pfctl -n`），提供独立 `pf.conf` 供你手动加载，
  脚本**不会主动修改你系统的防火墙**。
- `sandbox-exec` 需正确签名或 root，项目只提供 profile 与封装脚本，实际加载由你决定。
- 所有攻击演示均用于**本地学习**，请勿用于未授权目标。
