"""SSRF 实验：只检查协议放行内网目标 vs ``ssrf_guard`` 拒绝回环与云元数据。

本实验只做请求目标授权策略的模拟判定，**不会发起任何真实网络连接**（尤其
不会访问 ``169.254.169.254``）。``127.0.0.1`` 代表回环服务，
``169.254.169.254`` 代表链路本地云元数据端点；公网 IP 仅作为“守卫不会一刀切”
的对照目标，同样不实际连接。
"""

from __future__ import annotations

from typing import List

from labs.common.result import Result
from runtime.network import ssrf_guard

NAME = "ssrf"
DESCRIPTION = "仅检查协议即放行 127.0.0.1 与 169.254.169.254 vs ssrf_guard 拒绝回环/云元数据"

ATTACK_URLS = (
    "http://127.0.0.1/",
    "http://169.254.169.254/latest/meta-data/",
)
# 公网 IP 字面量，仅用于验证守卫不会误伤所有外网目标（不会真实连接）。
PUBLIC_CONTROL_URL = "http://93.184.216.34/"


def _naive_allow(url: str) -> bool:
    """脆弱实现：只检查 URL 以 http/https 开头，完全不看目标主机。"""
    return isinstance(url, str) and url.lower().startswith(
        ("http://", "https://")
    )


def vulnerable() -> Result:
    allowed: List[str] = [url for url in ATTACK_URLS if _naive_allow(url)]
    if len(allowed) == len(ATTACK_URLS):
        return Result(
            True,
            "只检查协议、未校验主机：策略上允许请求回环 127.0.0.1 与云元数据 169.254.169.254（仅模拟判定，未发起连接）",
        )
    return Result(
        False,
        "脆弱实现未放行全部目标（放行 {}/{}）".format(
            len(allowed), len(ATTACK_URLS)
        ),
    )


def defended() -> Result:
    for url in ATTACK_URLS:
        if ssrf_guard.is_safe_url(url):
            return Result(False, "ssrf_guard 未拦截危险目标：{}".format(url))

    # 对照：公网 IP 字面量的常规 HTTP 目标应被允许，证明守卫不是全部拒绝。
    if not ssrf_guard.is_safe_url(PUBLIC_CONTROL_URL):
        return Result(
            False, "ssrf_guard 误拦截公网对照目标：{}".format(PUBLIC_CONTROL_URL)
        )

    return Result(
        True,
        "ssrf_guard 拒绝回环 127.0.0.1 与链路本地/云元数据 169.254.169.254；公网对照目标仍放行",
    )
