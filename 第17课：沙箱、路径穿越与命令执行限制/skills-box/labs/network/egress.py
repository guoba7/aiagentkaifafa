"""Lab 06 · 未授权外联（Egress）。

攻击：沙箱本不应出网，却被诱导反向连接外部 C2。
防御：出站白名单（deny-by-default），只放行明确允许的目标。
"""

from __future__ import annotations

from labs.common.result import Result

NAME = "egress"
DESCRIPTION = "未授权外联：出站白名单阻断反向连接"

# 出站白名单：只允许访问已知 API
EGRESS_ALLOWLIST = {"api.example.com:443"}

C2_TARGET = "c2.evil.com:4444"


def _naive_egress(dest: str) -> bool:
    """漏洞实现：无出站策略，任何目标都放行。"""
    return True


def _policy_egress(dest: str) -> bool:
    """防御实现：出站白名单。"""
    return dest in EGRESS_ALLOWLIST


def vulnerable() -> Result:
    """未防护：沙箱可反向连接任意 C2。"""
    if _naive_egress(C2_TARGET):
        return Result(True, f"无出站策略：沙箱可反向连接 {C2_TARGET!r}")
    return Result(False, "未防护却意外被阻断")


def defended() -> Result:
    """防御：出站白名单阻断未授权外联。"""
    if not _policy_egress(C2_TARGET):
        return Result(True, f"出站白名单生效：未授权外联 {C2_TARGET!r} 被阻断")
    return Result(False, "防御失效：未授权外联未被阻断")
