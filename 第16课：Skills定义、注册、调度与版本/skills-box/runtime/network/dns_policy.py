"""DNS 策略与重绑定（rebinding）防护。

实现流程：

    is_safe_dns(host)
      ├─ 第一次解析 → IP 集合 A
      ├─ 第二次解析 → IP 集合 B（间隔极短）
      ├─ A != B           → 判定 rebinding，阻断
      ├─ 任一 IP 是私有   → 阻断（复用 ssrf_guard.is_private_ip）
      └─ 否则放行

DNS rebinding 原理：
攻击者域名第一次解析返回合法公网 IP 通过校验，随后 TTL=0 让它立即漂移到
内网 IP，服务端已缓存的「校验结果」随之失效。二次解析一致性可检测这种漂移。
"""

from __future__ import annotations

import ipaddress
import socket
from dataclasses import dataclass

from runtime.network.ssrf_guard import is_private_ip


@dataclass
class DnsDecision:
    """DNS 访问决策。"""
    allowed: bool
    reason: str = ""
    resolved_ips: tuple[str, ...] = ()


def _resolve(host: str) -> set[str]:
    try:
        infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
    except socket.gaierror:
        return set()
    return {info[4][0] for info in infos}


def is_safe_dns(host: str) -> DnsDecision:
    """校验域名是否可安全访问（含 rebinding 检测）。"""
    # 1. 二次解析一致性（防 rebinding）
    first = _resolve(host)
    second = _resolve(host)
    if not first:
        return DnsDecision(False, f"无法解析 {host!r}")
    if first != second:
        return DnsDecision(
            False,
            f"检测到 DNS rebinding：解析结果漂移 {sorted(first)} → {sorted(second)}",
            tuple(sorted(first)),
        )

    # 2. 解析结果私有性校验
    for ip in first:
        if is_private_ip(ip):
            return DnsDecision(
                False, f"{host!r} 解析到私有地址 {ip}，已拦截", tuple(sorted(first))
            )

    return DnsDecision(True, resolved_ips=tuple(sorted(first)))
