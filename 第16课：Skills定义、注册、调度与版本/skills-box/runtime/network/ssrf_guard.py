"""SSRF 防护（服务端请求伪造）。

实现流程：

    is_safe_url(url)
      ├─ parse_url()            解析 scheme/host/port
      ├─ _ip_literals(host)     识别 IP 及各种混淆写法（十进制/八进制/十六进制/IPv6 映射）
      ├─ _resolve_all(host)     对域名做 DNS 解析，取全部 A/AAAA 记录
      └─ any(is_private(ip)) → block

必须拦截的绕过手法：
- 整数 IP：       2130706433     → 127.0.0.1
- 十六进制 IP：   0x7f000001     → 127.0.0.1
- 八进制 IP：     0177.0.0.1     → 127.0.0.1
- 短写 IP：       127.1          → 127.0.0.1
- IPv6 映射：     ::ffff:127.0.0.1
- 云 metadata：   169.254.169.254
"""

from __future__ import annotations

import ipaddress
import socket
from dataclasses import dataclass
from urllib.parse import urlparse

# 需要额外阻断的特殊地址（metadata 端点，属链路本地 169.254.0.0/16，这里显式点名）
CLOUD_METADATA_IP = ipaddress.ip_address("169.254.169.254")

# 允许的协议（仅 http/https，杜绝 file:// gopher:// dict:// 等 SSRF 常用协议）
ALLOWED_SCHEMES = {"http", "https"}


@dataclass
class UrlDecision:
    """URL 访问决策。"""
    allowed: bool
    reason: str = ""


def is_private_ip(ip: str | ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """判断一个 IP 是否属于私有/保留区间（不应被服务端主动访问）。"""
    addr = ipaddress.ip_address(ip)

    # 云 metadata 端点（AWS/GCP/Azure 通用 169.254.169.254）
    if addr == CLOUD_METADATA_IP:
        return True

    # 环回、链路本地、组播、保留、未指定、私有网段
    return (
        addr.is_loopback
        or addr.is_link_local
        or addr.is_multicast
        or addr.is_reserved
        or addr.is_unspecified
        or addr.is_private
    )


def _ip_literals(host: str) -> list[ipaddress._BaseAddress]:
    """尝试把 host 直接解释为 IP 字面量，覆盖各种混淆写法。

    正常域名会在此返回空列表，转入 DNS 解析分支。
    """
    results: list[ipaddress._BaseAddress] = []
    raw = host.strip()

    # 去掉 IPv6 方括号
    if raw.startswith("[") and raw.endswith("]"):
        raw = raw[1:-1]

    candidates = [raw]

    # 纯数字 → 按 32 位整数解释（2130706433 → 127.0.0.1）
    if raw.isdigit():
        candidates.append(str(int(raw)))

    for cand in candidates:
        try:
            results.append(ipaddress.ip_address(cand))
        except ValueError:
            # 短写/十六进制/八进制点分：socket.inet_aton 会宽松解析
            # 但 inet_aton 也接受域名，需排除非点分形态
            if _looks_like_ipv4_literal(cand):
                try:
                    packed = socket.inet_aton(cand)
                    results.append(ipaddress.ip_address(packed))
                except OSError:
                    pass
    return results


def _looks_like_ipv4_literal(s: str) -> bool:
    """粗判是否为 IPv4 字面量形态（含短写），排除域名。"""
    parts = s.split(".")
    if not (1 <= len(parts) <= 4):
        return False
    for p in parts:
        if p == "":
            return False
        # 允许十进制/八进制/十六进制数字段
        p = p.lower()
        if p.startswith("0x"):
            p = p[2:]
        if not p or not all(c in "0123456789abcdef" for c in p):
            return False
    return True


def _resolve_all(host: str) -> list[ipaddress._BaseAddress]:
    """对域名做完整 DNS 解析，返回全部 A/AAAA 记录。"""
    try:
        infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
    except socket.gaierror:
        return []
    ips = {info[4][0] for info in infos}
    return [ipaddress.ip_address(ip) for ip in ips]


def _resolve_host_ips(host: str) -> list[ipaddress._BaseAddress]:
    """综合 IP 字面量与 DNS 解析，得到 host 对应的全部 IP。"""
    literals = _ip_literals(host)
    if literals:
        return literals
    return _resolve_all(host)


def is_safe_url(url: str) -> UrlDecision:
    """判断一个 URL 是否可被服务端安全地发起请求（SSRF 校验入口）。"""
    try:
        parsed = urlparse(url)
    except ValueError as exc:
        return UrlDecision(False, f"URL 解析失败: {exc}")

    # 1. 协议白名单：只允许 http/https
    if parsed.scheme.lower() not in ALLOWED_SCHEMES:
        return UrlDecision(False, f"协议 {parsed.scheme!r} 不允许（仅 http/https）")

    host = parsed.hostname
    if not host:
        return UrlDecision(False, "缺少主机名")

    # 2. 解析出 host 的全部 IP，逐个做私有判断
    ips = _resolve_host_ips(host)
    if not ips:
        return UrlDecision(False, f"无法解析主机 {host!r}")

    for ip in ips:
        if is_private_ip(ip):
            return UrlDecision(False, f"目标 {host!r} 解析到私有/保留地址 {ip}，已拦截")

    return UrlDecision(True)
