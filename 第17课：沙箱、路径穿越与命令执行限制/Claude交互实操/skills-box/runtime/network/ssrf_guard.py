"""网络层 SSRF 防护原语。

对外契约：

- ``is_safe_ip(address)``：判断单个 IP 是否为可访问的公网地址。
- ``is_safe_host(host, resolver=None)``：判断主机是否安全。IP 字面量直接做地址
  分类；域名先做基本语法校验，再解析为 IP 列表并逐个检查，**任一解析结果不安全
  即整体拒绝**；解析失败或返回空列表同样拒绝（fail closed）。
- ``is_safe_url(url, resolver=None)``：只允许 ``http`` / ``https`` 协议、常规 Web
  端口（80、443、8000、8080、8443），拒绝带用户信息的 URL，再对主机名调用
  ``is_safe_host``。

默认拒绝的地址范围包括：

- 回环：``127.0.0.0/8``、``::1``、域名 ``localhost`` / ``*.localhost``；
- 私网：``10.0.0.0/8``、``172.16.0.0/12``、``192.168.0.0/16``、``fc00::/7``；
- 链路本地与云元数据：``169.254.0.0/16``（含 ``169.254.169.254``）、
  ``fe80::/10``、``fd00:ec2::254``；
- 其他非公网地址：未指定地址、CGNAT、组播、保留/文档/基准测试网段等；
- IPv4-mapped IPv6（如 ``::ffff:127.0.0.1``）会先还原为 IPv4 再判断。

``resolver`` 可注入本地测试解析器（接收规范化域名、返回 IP 字符串的可迭代
对象），从而在不发起真实 DNS 查询的前提下验证策略。默认解析器使用
``socket.getaddrinfo``；在课堂实验中应传入本地模拟解析器，或只使用 IP 字面量。

注意：``is_safe_url`` 只做请求前的静态策略判定，不负责建立连接；要完整防御
DNS rebinding，还需要配合 ``dns_policy.resolve_pinned`` 固定已校验地址。
"""

from __future__ import annotations

import ipaddress
import re
import socket
from typing import Callable, Iterable, List, Optional, Union
from urllib.parse import urlsplit

__all__ = [
    "ALLOWED_SCHEMES",
    "ALLOWED_PORTS",
    "CLOUD_METADATA_IPS",
    "is_safe_ip",
    "is_safe_host",
    "is_safe_url",
]

ALLOWED_SCHEMES = frozenset({"http", "https"})
ALLOWED_PORTS = frozenset({80, 443, 8000, 8080, 8443})
CLOUD_METADATA_IPS = frozenset({"169.254.169.254", "fd00:ec2::254"})

Resolver = Callable[[str], Iterable[str]]
IPAddress = Union[ipaddress.IPv4Address, ipaddress.IPv6Address]

# 显式列出的非公网网段；同时要求 ip.is_global 为真，避免 Python 版本差异。
_BLOCKED_NETWORKS = (
    ipaddress.ip_network("0.0.0.0/8"),
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("100.64.0.0/10"),
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("169.254.0.0/16"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.0.0.0/24"),
    ipaddress.ip_network("192.0.2.0/24"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("198.18.0.0/15"),
    ipaddress.ip_network("198.51.100.0/24"),
    ipaddress.ip_network("203.0.113.0/24"),
    ipaddress.ip_network("224.0.0.0/4"),
    ipaddress.ip_network("240.0.0.0/4"),
    ipaddress.ip_network("::/128"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("100::/64"),
    ipaddress.ip_network("2001:db8::/32"),
    ipaddress.ip_network("fc00::/7"),
    ipaddress.ip_network("fe80::/10"),
    ipaddress.ip_network("ff00::/8"),
)

_HOST_LABEL_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")


def _parse_ip(value: object) -> Optional[IPAddress]:
    if isinstance(value, (ipaddress.IPv4Address, ipaddress.IPv6Address)):
        return value
    if not isinstance(value, str):
        return None
    try:
        return ipaddress.ip_address(value)
    except ValueError:
        return None


def is_safe_ip(address: object) -> bool:
    """单个 IP 是公网地址时返回 True；回环/私网/链路本地/保留等一律 False。"""
    ip = _parse_ip(address)
    if ip is None:
        return False

    # IPv4-mapped IPv6 还原成 IPv4，防止 ::ffff:127.0.0.1 绕过。
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped

    if not ip.is_global:
        return False
    for network in _BLOCKED_NETWORKS:
        if ip.version == network.version and ip in network:
            return False
    return True


def _normalize_host(host: object) -> Optional[str]:
    """规范化主机字符串；含空白、控制字符、非法字符时返回 None。"""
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
    return normalized


def _is_valid_hostname(host: str) -> bool:
    labels = host.split(".")
    if not labels:
        return False
    return all(label and _HOST_LABEL_RE.match(label) for label in labels)


def _default_resolver(host: str) -> List[str]:
    """默认解析器：使用系统解析器；仅在直接调用且未注入 resolver 时触发。"""
    infos = socket.getaddrinfo(host, 80, type=socket.SOCK_STREAM)
    addresses: List[str] = []
    for info in infos:
        address = str(info[4][0])
        if "%" in address:  # 去掉 IPv6 zone id
            address = address.split("%", 1)[0]
        if address not in addresses:
            addresses.append(address)
    return addresses


def is_safe_host(
    host: object,
    resolver: Optional[Resolver] = None,
) -> bool:
    """判断主机是否可以安全访问。

    - 回环/私网/链路本地/云元数据 IP、``localhost`` 及 ``*.localhost`` 返回 False；
    - 域名解析出的**所有**地址都必须是公网地址，任一不安全或解析失败返回 False；
    - ``resolver`` 可注入本地模拟解析器，避免真实 DNS 查询。
    """
    normalized = _normalize_host(host)
    if normalized is None:
        return False

    if normalized == "localhost" or normalized.endswith(".localhost"):
        return False

    literal = _parse_ip(normalized)
    if literal is not None:
        return is_safe_ip(literal)

    if not _is_valid_hostname(normalized):
        return False

    resolve = _default_resolver if resolver is None else resolver
    try:
        raw_addresses = resolve(normalized)
    except Exception:
        return False

    if raw_addresses is None:
        return False
    if isinstance(raw_addresses, str):
        raw_addresses = [raw_addresses]
    try:
        addresses = list(raw_addresses)
    except TypeError:
        return False
    if not addresses:
        return False

    for address in addresses:
        if isinstance(address, str):
            cleaned = address.strip()
            if cleaned.startswith("[") and cleaned.endswith("]"):
                cleaned = cleaned[1:-1]
            if "%" in cleaned:
                cleaned = cleaned.split("%", 1)[0]
            if not is_safe_ip(cleaned):
                return False
        elif not is_safe_ip(address):
            return False

    return True


def is_safe_url(url: object, resolver: Optional[Resolver] = None) -> bool:
    """判断 URL 是否允许作为请求目标。

    仅接受 ``http`` / ``https``，仅接受常规 Web 端口，拒绝带用户名/口令的
    URL、反斜杠与控制字符，并对主机调用 ``is_safe_host``。
    """
    if not isinstance(url, str) or not url:
        return False
    if "\\" in url:
        return False
    if any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in url):
        return False

    try:
        parts = urlsplit(url)
    except ValueError:
        return False

    scheme = parts.scheme.lower()
    if scheme not in ALLOWED_SCHEMES:
        return False
    if not parts.netloc:
        return False

    try:
        if parts.username is not None or parts.password is not None:
            return False
        port = parts.port
        host = parts.hostname
    except ValueError:
        return False

    if not host:
        return False
    if port is None:
        port = 443 if scheme == "https" else 80
    if port not in ALLOWED_PORTS:
        return False

    return is_safe_host(host, resolver=resolver)
