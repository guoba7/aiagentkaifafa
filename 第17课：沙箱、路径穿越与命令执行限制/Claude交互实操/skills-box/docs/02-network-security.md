# 02 · 网络安全

网络层控制“能连到哪里去、能把什么数据带出去”。本域实验室位于 `labs/network/`，防护原语位于 `runtime/network/`，PF 规则素材位于 `runtime/network/pf/`。所有实验只做策略模拟或 `127.0.0.1` 回环测试，不访问外网。

## 1. 威胁模型

- **SSRF**：应用按用户提供的 URL 发起请求，攻击者诱导服务访问 `127.0.0.1`、内网私网地址或云元数据 `169.254.169.254`。
- **DNS rebinding**：域名第一次解析为公网 IP 通过校验，连接前 DNS 改指向内网地址，应用若重新解析就会访问内网目标。
- **未授权外联**：后门或受控进程连接任意域名、仿冒域名或内网端口，把数据外传或横向移动。
- **端口滥用**：允许访问非常规端口或只检查协议，导致内网服务被探测。
- **边界配置错误**：默认放行、网段遗漏或误加载防火墙规则。

## 2. 防御原理

### 2.1 SSRF 校验：`runtime/network/ssrf_guard.py`

`is_safe_url` 仅允许 `http/https` 与常规 Web 端口（80、443、8000、8080、8443），拒绝带用户信息的 URL 与反斜杠；`is_safe_host` / `is_safe_ip` 默认拒绝回环（`127/8`、`::1`、`localhost`）、私网（`10/8`、`172.16/12`、`192.168/16`、`fc00::/7`）、链路本地与云元数据（`169.254/16`、`fe80::/10`）、IPv4-mapped IPv6 与保留网段。域名解析结果必须全部是公网地址，任一不安全或解析失败即整体拒绝；支持注入本地 `resolver`。

### 2.2 地址固定：`runtime/network/dns_policy.py`

`resolve_pinned(host, resolver=None)` 一次解析、逐地址调用 `ssrf_guard.is_safe_ip` 校验，任一私网记录即整体拒绝；通过后返回不可变 `PinnedTarget`，连接阶段应直接使用 `target.ip` 并用 `verify_pinned_address` 核对，禁止再次解析。不传 `resolver` 时不发起真实 DNS 查询（默认只接受 IP 字面量，fail closed）。

### 2.3 拦截代理：`runtime/network/proxy_guard.py`

`GuardHandler` 基于 `http.server.BaseHTTPRequestHandler`，对 `CONNECT host:port` 与普通 HTTP 请求目标（绝对形式或结合 `Host` 头的源站形式）统一调用 `ssrf_guard.is_safe_url`：拒绝返回 `403 Forbidden`，放行返回 `501 Not Implemented` 并标注 `allow-validation-only`（只校验、不转发，绝不向上游发流量）。`create_proxy_server()` 默认绑定 `127.0.0.1:0` 随机空闲端口，拒绝非回环绑定。

### 2.4 PF 出站过滤规则素材

- `runtime/network/pf/egress.rules`：`block all` 默认拒绝、`pass quick on lo0 all` 放行回环、显式阻断 `22/25/3306/6379/27017` 出站端口、仅放行 `443` 出站。
- `runtime/network/pf/ssrf_block.rules`：阻断 RFC1918、回环 `127/8`、链路本地与 metadata `169.254/16`、IPv6 `fc00::/7` 与 `fe80::/10`，与 `ssrf_guard` 构成纵深防御。
- 两个文件**仅作语法参考与教学素材**，不被任何 Python 模块加载；加载规则会修改系统防火墙。

## 3. 实现流程讲解

1. **协议与端口校验**：解析 URL，拒绝非 `http/https`、非常规端口、用户信息与异常字符。
2. **主机与解析校验**：IP 字面量直接分类；域名通过解析器拿到全部 IP 后逐个校验，任一项失败即拒绝。
3. **一次解析并固定**：`resolve_pinned` 把通过校验的公网 IP 固定到 `PinnedTarget`，后续连接用 `verify_pinned_address` 确认实际地址仍是固定公网 IP，抵御 DNS rebinding。
4. **出口白名单**：`labs/network/egress.py` 在 `ssrf_guard` 之外再做精确域名白名单，阻断未授权域名、仿冒域名、私网与元数据目标。
5. **网络层兜底**：真实主机可把 PF 规则作为出口层补充，但必须人工审查并仅用 `-n` 做语法校验；实验本身使用本地模拟解析器，不发起外网连接。

## 4. 上手

```bash
# SSRF 判定：回环/元数据返回 False，公网 IP 返回 True
python3 -c "from runtime.network import ssrf_guard; print(ssrf_guard.is_safe_url('http://127.0.0.1/'), ssrf_guard.is_safe_url('http://169.254.169.254/latest/meta-data/'), ssrf_guard.is_safe_url('https://93.184.216.34/'))"

# DNS 固定：使用本地模拟解析器，不发起真实 DNS 查询
python3 -c "from runtime.network import dns_policy; print(dns_policy.resolve_pinned('cdn.example.test', resolver=lambda h: ['93.184.216.34']))"

# 相关单元测试
python3 -m unittest tests.test_guards.SsrfGuardTests tests.test_network_data_guards.DnsPolicyTests tests.test_network_data_guards.ProxyGuardTests -v
```

PF 规则仅允许做语法校验（`-n` 只解析、不加载）：

```bash
pfctl -n -f runtime/network/pf/egress.rules
pfctl -n -f runtime/network/pf/ssrf_block.rules
```

> 严禁执行 `pfctl -f runtime/network/pf/*.rules` 加载规则或 `pfctl -e` 启用 pf；语法校验也应在确认环境允许后执行。
