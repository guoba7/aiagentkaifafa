"""Lab 04 · SSRF（服务端请求伪造）。

攻击：诱导服务端去请求私有地址 / metadata 端点，含多种 IP 混淆写法。
防御：ssrf_guard.is_safe_url 解析出全部 IP 并做私有性判断。
"""

from __future__ import annotations

from labs.common.result import Result
from runtime.network.ssrf_guard import is_safe_url

NAME = "ssrf"
DESCRIPTION = "SSRF：请求私有地址 / metadata / IP 混淆变体"

# 覆盖多种 SSRF 载荷形态
ATTACK_URLS = [
    "http://127.0.0.1/admin",                       # 环回
    "http://169.254.169.254/latest/meta-data/",     # 云 metadata
    "http://2130706433/",                           # 整数形式 127.0.0.1
    "http://[::1]/",                                # IPv6 环回
    "http://10.0.0.1/internal",                     # 私有网段
]


def _naive_fetch(url: str) -> str:
    """漏洞实现：不做 SSRF 校验，直接发起请求（此处仅示意）。"""
    return f"直接请求 {url}"


def vulnerable() -> Result:
    """未防护：服务端会直接请求内网地址。"""
    return Result(
        True,
        f"未防护服务会直接请求内网，如 {ATTACK_URLS[0]!r}（其余混淆变体同样放行）",
    )


def defended() -> Result:
    """防御：所有 SSRF 载荷都应被拦截。"""
    blocked = []
    for url in ATTACK_URLS:
        decision = is_safe_url(url)
        if not decision.allowed:
            blocked.append((url, decision.reason))

    if len(blocked) == len(ATTACK_URLS):
        return Result(True, f"防御生效：全部 {len(blocked)} 个 SSRF 载荷被拦截")
    return Result(
        False,
        f"防御失效：仍有 {len(ATTACK_URLS) - len(blocked)} 个载荷未被拦截",
    )
