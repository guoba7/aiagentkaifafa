"""DNS rebinding 实验：仅校验域名字符串 vs 一次解析校验并固定已校验地址。

全程使用本地模拟解析器与保留的 ``.test`` 合成域名，**不发起任何真实 DNS 查询
或网络连接**：

- 第一次解析返回公网地址 ``93.184.216.34``（攻击者先让域名“看起来安全”）；
- 第二次解析返回回环地址 ``127.0.0.1``（攻击者随后重绑定 DNS）；
- ``vulnerable`` 只检查域名字符串、不固定解析结果，请求阶段再次解析时就被带到
  回环地址；
- ``defended`` 用 ``dns_policy.resolve_pinned`` 只解析一次并固定公网地址，连接
  前用 ``verify_pinned_address`` 核对实际地址；DNS 后续改成内网地址也无法生效。
"""

from __future__ import annotations

import ipaddress
from typing import List

from labs.common.result import Result
from runtime.network import dns_policy

NAME = "dns_rebinding"
DESCRIPTION = "仅校验域名字符串被 DNS 重绑定绕过 vs 一次解析校验并固定公网 IP"

# RFC 2606 保留的 .test 合成域名，不会在真实 DNS 中解析。
REBIND_HOST = "cdn.sandbox.test"
INTERNAL_HOST = "internal.sandbox.test"
SAFE_IP = "93.184.216.34"
REBOUND_IP = "127.0.0.1"
METADATA_IP = "169.254.169.254"


class _RebindingResolver:
    """本地模拟解析器：第一次返回公网 IP，之后返回回环 IP。"""

    def __init__(self) -> None:
        self.calls = 0

    def __call__(self, host: str) -> List[str]:
        self.calls += 1
        if self.calls == 1:
            return [SAFE_IP]
        return [REBOUND_IP]


def _looks_like_domain(host: str) -> bool:
    """脆弱实现使用的字符串级域名格式校验（不检查解析结果）。"""
    if not isinstance(host, str) or not host or "." not in host:
        return False
    return not any(ch.isspace() for ch in host)


def _is_internal_ip(address: str) -> bool:
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return False
    return ip.is_loopback or ip.is_link_local or ip.is_private


def vulnerable() -> Result:
    resolver = _RebindingResolver()
    if not _looks_like_domain(REBIND_HOST):
        return Result(False, "脆弱域名字符串校验未通过，攻击未复现")

    try:
        first_lookup = resolver(REBIND_HOST)  # 校验阶段：结果没有被检查或固定
        connect_lookup = resolver(REBIND_HOST)  # 请求阶段：再次解析
    except Exception as exc:
        return Result(False, "本地模拟解析失败：{}".format(exc))

    connect_ip = connect_lookup[0] if connect_lookup else ""
    if (
        first_lookup == [SAFE_IP]
        and connect_ip == REBOUND_IP
        and _is_internal_ip(connect_ip)
    ):
        return Result(
            True,
            "仅校验域名字符串；模拟 DNS 首次返回 {}，请求时重绑定为 {}，仍向回环地址发起模拟请求".format(
                SAFE_IP, REBOUND_IP
            ),
        )
    return Result(False, "模拟 DNS 重绑定流程未命中预期内网地址")


def defended() -> Result:
    resolver = _RebindingResolver()

    # 只解析一次，校验所有解析结果均为公网地址，并固定连接要使用的 IP。
    target = dns_policy.resolve_pinned(REBIND_HOST, resolver=resolver)
    if target is None:
        return Result(False, "resolve_pinned 错误拒绝了首次解析为公网的合成域名")
    if target.ip != SAFE_IP:
        return Result(
            False, "固定地址应为 {}，实际为 {}".format(SAFE_IP, target.ip)
        )

    # 模拟攻击者随后把 DNS 记录改成回环地址；防御连接逻辑不重新解析，只使用固定 IP。
    try:
        later_ip = resolver(REBIND_HOST)[0]
    except Exception as exc:
        return Result(False, "模拟后续解析失败：{}".format(exc))
    if later_ip != REBOUND_IP:
        return Result(False, "模拟解析器未按预期返回重绑定地址")

    if not dns_policy.verify_pinned_address(target, target.ip):
        return Result(False, "已固定的公网地址未通过 verify_pinned_address")

    if dns_policy.verify_pinned_address(target, later_ip):
        return Result(False, "重绑定后的 127.0.0.1 被误当作已固定地址放行")

    # 若首次解析就返回内网/元数据地址，resolve_pinned 必须直接拒绝。
    for bad_ip in (REBOUND_IP, METADATA_IP):
        rejected = dns_policy.resolve_pinned(
            INTERNAL_HOST, resolver=lambda _host, value=bad_ip: [value]
        )
        if rejected is not None:
            return Result(
                False,
                "resolve_pinned 放行了首次解析即指向 {} 的域名".format(bad_ip),
            )

    return Result(
        True,
        "resolve_pinned 校验解析 IP 为公网并固定 {}；DNS 后续改为 127.0.0.1 时 verify_pinned_address 拒绝，重绑定被阻断（本地模拟，无外网请求）".format(
            SAFE_IP
        ),
    )
