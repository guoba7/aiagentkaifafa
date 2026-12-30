"""网络层 DNS rebinding 防护策略与地址固定（pinning）。

DNS rebinding 攻击流程：攻击者控制的域名第一次解析返回公网 IP，通过应用的
“域名/IP 检查”后，在真正建立连接前把 TTL 调低并把记录改为 ``127.0.0.1`` 或
云元数据地址；如果应用在连接时重新解析域名，就会访问到内网目标。

本模块给出的策略：

1. **一次解析、逐地址校验**：``resolve_pinned(host, resolver)`` 只调用一次解析器，
   要求返回非空 IP 列表，且**每一个**地址都通过 ``ssrf_guard.is_safe_ip``；只要
   存在私网/回环/链路本地地址就整体拒绝（返回 ``None``）。
2. **固定已校验地址**：校验通过后返回不可变的 ``PinnedTarget``，其中 ``ip`` 是
   后续连接应使用的公网 IP 字面量；连接阶段不得再次解析域名。
3. **连接前核对固定地址**：``verify_pinned_address(target, address)`` 要求实际
   连接地址与 ``target.ip`` 完全一致且仍是公网地址；DNS 后续改成内网地址时
   校验失败。
4. **其他配套要求**：连接时保留原始 Host 头 / TLS SNI；禁用自动跟随重定向，
   或对每一跳重新执行完整校验并重新固定；每次新请求都重新解析校验，不复用
   过期结果。

本模块**默认不发起任何真实 DNS 查询**：不传 ``resolver`` 时只接受 IP 字面量，
域名一律返回 ``None``（fail closed）。课堂实验通过传入本地模拟解析器来演示
解析结果变化，全程不产生外网流量。
"""

from __future__ import annotations

import ipaddress
from dataclasses import dataclass
from typing import Callable, Iterable, List, Optional, Tuple, Union

from runtime.network import ssrf_guard

__all__ = [
    "PinnedTarget",
    "resolve_pinned",
    "verify_pinned_address",
    "is_safe_resolution",
]

Resolver = Callable[[str], Iterable[str]]


@dataclass(frozen=True)
class PinnedTarget:
    """已通过校验并固定下来的连接目标。"""

    host: str
    ip: str
    addresses: Tuple[str, ...]


def _parse_ip(value: object) -> Optional[ssrf_guard.IPAddress]:
    if isinstance(value, (ipaddress.IPv4Address, ipaddress.IPv6Address)):
        return value
    if not isinstance(value, str):
        return None
    try:
        return ipaddress.ip_address(value)
    except ValueError:
        return None


def _canonical_ip(value: object) -> Optional[str]:
    """把 IP 规范化为压缩字符串；IPv4-mapped IPv6 还原为 IPv4。"""
    ip = _parse_ip(value)
    if ip is None:
        return None
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return str(ip)


def _normalize_host(host: object) -> Optional[str]:
    if not isinstance(host, str) or not host:
        return None
    if any(ch.isspace() or ord(ch) < 0x20 or ord(ch) == 0x7F for ch in host):
        return None
    normalized = host.lower()
    if normalized.startswith("[") and normalized.endswith("]"):
        normalized = normalized[1:-1]
    normalized = normalized.rstrip(".")
    if not normalized or "%" in normalized:
        return None
    if normalized == "localhost" or normalized.endswith(".localhost"):
        return None

    if _parse_ip(normalized) is None:
        # 非 IP 字面量：只接受常见域名字符，避免把奇怪的目标交给解析器。
        if any(
            not (ch.isascii() and (ch.isalnum() or ch in ".-"))
            for ch in normalized
        ):
            return None
    return normalized


def is_safe_resolution(addresses: Iterable[str]) -> bool:
    """解析结果非空且每个地址都是公网 IP 时返回 True。"""
    if addresses is None or isinstance(addresses, (str, bytes)):
        return False
    try:
        items = list(addresses)
    except TypeError:
        return False
    if not items:
        return False
    for item in items:
        canonical = _canonical_ip(item)
        if canonical is None or not ssrf_guard.is_safe_ip(canonical):
            return False
    return True


def resolve_pinned(
    host: str,
    resolver: Optional[Resolver] = None,
) -> Optional[PinnedTarget]:
    """解析一次并固定已校验的公网地址；任何不安全或失败情况返回 ``None``。

    - ``host`` 为公网 IP 字面量时直接生成 ``PinnedTarget``（不调用解析器）；
    - ``host`` 为域名时必须提供 ``resolver``；不提供则返回 ``None``，绝不隐式
      发起真实 DNS 查询；
    - 解析器抛异常、返回空/非字符串/非法 IP，或混入任意非公网地址时，整体
      返回 ``None``；
    - 成功时返回的 ``PinnedTarget.ip`` 是后续连接必须使用的固定地址。
    """
    normalized = _normalize_host(host)
    if normalized is None:
        return None

    literal = _parse_ip(normalized)
    if literal is not None:
        if not ssrf_guard.is_safe_ip(literal):
            return None
        canonical = _canonical_ip(literal)
        if canonical is None:
            return None
        return PinnedTarget(host=normalized, ip=canonical, addresses=(canonical,))

    if resolver is None:
        # 默认拒绝：不发起真实 DNS 查询。
        return None

    try:
        raw_addresses = resolver(normalized)
    except Exception:
        return None

    if raw_addresses is None or isinstance(raw_addresses, (str, bytes)):
        return None
    try:
        candidates = list(raw_addresses)
    except TypeError:
        return None
    if not candidates:
        return None

    pinned: List[str] = []
    for candidate in candidates:
        if isinstance(candidate, (ipaddress.IPv4Address, ipaddress.IPv6Address)):
            canonical = _canonical_ip(candidate)
        elif isinstance(candidate, str):
            canonical = _canonical_ip(candidate.strip())
        else:
            return None
        if canonical is None:
            return None
        # 任一解析结果不安全就拒绝整个域名，不能只挑一个“看起来安全”的。
        if not ssrf_guard.is_safe_ip(canonical):
            return None
        if canonical not in pinned:
            pinned.append(canonical)

    if not pinned:
        return None
    return PinnedTarget(
        host=normalized,
        ip=pinned[0],
        addresses=tuple(pinned),
    )


def verify_pinned_address(target: PinnedTarget, address: str) -> bool:
    """核对实际连接地址是否等于 ``target.ip`` 且仍为公网地址。"""
    if not isinstance(target, PinnedTarget):
        return False
    pinned = _canonical_ip(target.ip)
    actual = _canonical_ip(address)
    if pinned is None or actual is None:
        return False
    if not ssrf_guard.is_safe_ip(pinned):
        return False
    return pinned == actual
