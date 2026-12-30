"""出口控制实验：未授权外联 vs 目标白名单 + 私网/元数据阻断。

使用本地模拟 DNS 表，不发起任何真实 DNS 查询或外网连接：

- ``vulnerable``：只检查协议，未授权域名、仿冒域名、解析到私网/元数据地址的域名
  以及直接指向 ``169.254.169.254`` 的目标全部放行；
- ``defended``：目标域名必须精确命中白名单 ``api.sandbox.test``，并且先通过
  ``ssrf_guard.is_safe_url`` 对解析 IP 做公网校验，阻断私网 ``10.0.0.5``、
  链路本地元数据 ``169.254.169.254``、未授权域名和仿冒域名。
"""

from __future__ import annotations

from typing import Dict, List, Tuple
from urllib.parse import urlsplit

from labs.common.result import Result
from runtime.network import ssrf_guard

NAME = "egress"
DESCRIPTION = "未授权外联（任意域名/私网/元数据/仿冒域名）vs 域名白名单 + ssrf_guard 阻断"

ALLOWED_DOMAINS = frozenset({"api.sandbox.test"})

# 本地模拟 DNS 记录：仅用于策略演示，不查询真实 DNS。
SIMULATED_DNS: Dict[str, Tuple[str, ...]] = {
    "api.sandbox.test": ("93.184.216.34",),
    "evil.sandbox.test": ("93.184.216.35",),
    "intranet.sandbox.test": ("10.0.0.5",),
    "metadata.sandbox.test": ("169.254.169.254",),
    "api.sandbox.test.evil.sandbox.test": ("93.184.216.36",),
}

UNAUTHORIZED_TARGETS = (
    "https://evil.sandbox.test/upload",
    "https://intranet.sandbox.test/admin",
    "https://metadata.sandbox.test/latest/meta-data/",
    "http://169.254.169.254/latest/meta-data/",
    "https://api.sandbox.test.evil.sandbox.test/steal",
)
AUTHORIZED_TARGET = "https://api.sandbox.test/v1/data"


def _local_resolver(host: str) -> List[str]:
    """本地模拟解析器：只查内置静态表，未收录的域名返回空列表（默认拒绝）。"""
    return list(SIMULATED_DNS.get(host.lower().rstrip("."), ()))


def _naive_allow(url: str) -> bool:
    """脆弱出口策略：只看协议，不限制目标域名与解析后的 IP 网段。"""
    return isinstance(url, str) and url.lower().startswith(
        ("http://", "https://")
    )


def vulnerable() -> Result:
    allowed: List[str] = [
        url for url in UNAUTHORIZED_TARGETS if _naive_allow(url)
    ]
    if len(allowed) == len(UNAUTHORIZED_TARGETS):
        return Result(
            True,
            "脆弱出口策略只看协议：未授权域名、仿冒域名、解析到 10.0.0.5 的内网域名以及 169.254.169.254 元数据地址全部放行（仅策略模拟，未发起连接）",
        )
    return Result(
        False,
        "脆弱策略未放行全部未授权目标（放行 {}/{}）".format(
            len(allowed), len(UNAUTHORIZED_TARGETS)
        ),
    )


def _egress_allowed(url: str) -> bool:
    """加固出口策略：先做 SSRF/公网校验，再做精确域名白名单匹配。"""
    if not ssrf_guard.is_safe_url(url, resolver=_local_resolver):
        return False
    try:
        host = (urlsplit(url).hostname or "").lower().rstrip(".")
    except ValueError:
        return False
    return host in ALLOWED_DOMAINS


def defended() -> Result:
    for url in UNAUTHORIZED_TARGETS:
        if _egress_allowed(url):
            return Result(False, "出口策略错误放行未授权目标：{}".format(url))

    if not _egress_allowed(AUTHORIZED_TARGET):
        return Result(
            False, "出口策略误拦截白名单目标：{}".format(AUTHORIZED_TARGET)
        )

    return Result(
        True,
        "白名单仅放行 api.sandbox.test；ssrf_guard + 本地模拟 DNS 阻断未授权/仿冒域名、私网 10.0.0.5 与链路本地 169.254.169.254",
    )
