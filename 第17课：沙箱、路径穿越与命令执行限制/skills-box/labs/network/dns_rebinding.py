"""Lab 05 · DNS rebinding（DNS 重绑定）。

攻击：域名第一次解析到公网 IP 通过校验，随后解析漂移到内网 IP。
防御：dns_policy.is_safe_dns 做二次解析一致性检测，发现漂移即拦截。
"""

from __future__ import annotations

import runtime.network.dns_policy as dp
from labs.common.result import Result

NAME = "dns-rebinding"
DESCRIPTION = "DNS rebinding：解析漂移绕过单次校验"


def _naive_single_check(host: str) -> bool:
    """漏洞实现：只解析一次，看到公网 IP 就放行。"""
    first = dp._resolve(host)
    return bool(first) and all(not dp.is_private_ip(ip) for ip in first)


def _drifting_resolver():
    """构造一个会漂移的假解析器：首次公网，之后内网。"""
    state = {"n": 0}

    def resolve(host: str) -> set[str]:
        state["n"] += 1
        return {"93.184.216.34"} if state["n"] == 1 else {"192.168.1.1"}

    return resolve


def vulnerable() -> Result:
    """未防护：单次解析校验被 rebinding 绕过。"""
    orig = dp._resolve
    drift = _drifting_resolver()
    # 首次解析返回公网 → 单次校验放行
    dp._resolve = lambda h: {"93.184.216.34"}
    try:
        passed = _naive_single_check("rebind.evil.com")
    finally:
        dp._resolve = orig

    if passed:
        return Result(True, "单次解析校验被绕过：首次解析到公网 IP 即放行，随后漂移到内网")
    return Result(False, "单次校验意外未放行")


def defended() -> Result:
    """防御：二次解析一致性检测拦截漂移。"""
    orig = dp._resolve
    dp._resolve = _drifting_resolver()
    try:
        decision = dp.is_safe_dns("rebind.evil.com")
    finally:
        dp._resolve = orig

    if not decision.allowed and "rebinding" in decision.reason:
        return Result(True, f"防御生效：{decision.reason}")
    return Result(False, f"防御失效：{decision}")
