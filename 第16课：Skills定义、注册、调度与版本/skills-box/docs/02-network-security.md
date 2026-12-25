# 02 · 网络安全

> 对应实现：`runtime/network/`（`ssrf_guard.py`、`dns_policy.py`、`proxy_guard.py`、`pf/`）
> 对应实验：`labs/network/`（SSRF、DNS rebinding、未授权外联）

## 1. 威胁模型

网络层的核心风险是**让受保护的服务/沙箱去访问它本不该访问的网络资源**：

- **SSRF（Server-Side Request Forgery）**：服务端按用户输入发请求，攻击者让它访问内网
  （`127.0.0.1`、`10.0.0.0/8`、`169.254.169.254` 云 metadata）。
- **DNS rebinding**：域名第一次解析到合法公网 IP（通过校验），随后解析漂移到内网 IP。
- **未授权外联（Egress）**：沙箱本不应出网，但被诱导反向连接（回连 C2）。

## 2. 防御原理

### 2.1 SSRF 防护（ssrf_guard）
校验目标地址是否落在**私有/保留网段**：

```
解析 URL → 提取 host
  ├─ host 是 IP？   → 直接判断 is_private_ip()
  └─ host 是域名？  → DNS 解析出全部 A/AAAA 记录，逐个判断 is_private_ip()
                      任一 IP 是私有 → 阻断
```

必须覆盖的**绕过手法**：
- 十进制/八进制/十六进制 IP（`2130706433` = `127.0.0.1`）
- 短写 IP（`127.1`）
- IPv6 映射 IPv4（`::ffff:127.0.0.1`）
- 域名伪装 + DNS rebinding

### 2.2 DNS 策略（dns_policy）
- **二次解析一致性**：解析两次，若结果集不同 → 判定 rebinding，阻断。
- **解析结果校验**：所有解析出的 IP 都必须是公网白名单。

### 2.3 出站过滤（pf）
- 默认 `block all`，仅放行显式允许的出口（deny-by-default）。
- `pf/egress.rules` 演示「只放行回环 + 指定端口」，`pf/ssrf_block.rules` 阻断私有网段与 metadata IP。

## 3. 实现流程讲解

`ssrf_guard.py` 的核心调用链：

```
is_safe_url(url)
  ├─ parse_url(url)            # urllib.parse 解析 scheme/host/port
  ├─ _parse_ip_literals(host)  # 识别 IP 及各种混淆写法
  │     ├─ 十进制点分 → socket.inet_aton
  │     ├─ 整数 → ipaddress.IPv4Address
  │     └─ IPv6/映射 → ipaddress.ip_address
  ├─ _resolve_all(host)        # socket.getaddrinfo 取全部地址
  └─ any(is_private(ip)) → block
```

`is_private_ip()` 使用 `ipaddress` 标准库判断是否落在 RFC1918、环回、链路本地、
`0.0.0.0/8`、`169.254.169.254`（metadata）等保留区间。

## 4. 上手

```bash
# 用 proxy_guard 起一个本地拦截代理（默认 :8080），把 SSRF 流量导向它
python3 -m runtime.network.proxy_guard

# 校验 PF 规则语法（不修改系统防火墙）
pfctl -n -f runtime/network/pf/egress.rules
```
