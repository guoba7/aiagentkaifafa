"""输入校验与命令注入防护。

实现流程（两道防线）：

    首选：白名单校验 validate_whitelist()
      └─ 只允许 [A-Za-z0-9._-]，其余一律拒绝（deny-by-default）

    兜底：注入特征检测 detect_command_injection()
      └─ 扫描 shell 元字符 / 命令替换 / 逻辑连接符

理念：
- 白名单是最可靠的输入校验；黑名单（枚举危险字符）只能做纵深防御的补充。
- 根本解法是「不用 shell 拼接」：subprocess.run([...], shell=False) + 参数列表。
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# 危险 shell 元字符 / 语法（用于黑名单兜底）
_SHELL_META = re.compile(r"[;&|`$()<>\\\"']|\n|\r")
# 命令替换与重定向
_SUBSTITUTION = re.compile(r"\$\(|`|\$\[|>\s*/|<\s*/")
# 逻辑连接符（&&、||、; 连续）
_LOGICAL = re.compile(r"&&|\|\||;;")


@dataclass
class InputDecision:
    allowed: bool
    reason: str = ""


def validate_whitelist(value: str, pattern: str = r"[A-Za-z0-9._-]+") -> InputDecision:
    """白名单校验：整串必须完全匹配允许字符集。

    re.fullmatch 保证「整串匹配」，而非「含有一个合法子串」。
    """
    if not isinstance(value, str):
        return InputDecision(False, "输入必须是字符串")
    if re.fullmatch(pattern, value):
        return InputDecision(True)
    return InputDecision(False, f"输入 {value!r} 包含白名单之外的字符")


def detect_command_injection(value: str) -> InputDecision:
    """检测输入中是否携带命令注入特征（黑名单兜底）。"""
    if _SHELL_META.search(value):
        return InputDecision(False, f"检测到 shell 元字符: {value!r}")
    if _SUBSTITUTION.search(value):
        return InputDecision(False, f"检测到命令替换/重定向: {value!r}")
    if _LOGICAL.search(value):
        return InputDecision(False, f"检测到逻辑连接符: {value!r}")
    return InputDecision(True)


def is_safe_input(value: str) -> InputDecision:
    """综合校验：先白名单，再注入特征检测。"""
    wl = validate_whitelist(value)
    if wl.allowed:
        return wl
    inj = detect_command_injection(value)
    if not inj.allowed:
        return inj
    return InputDecision(False, f"输入 {value!r} 未通过白名单校验")
