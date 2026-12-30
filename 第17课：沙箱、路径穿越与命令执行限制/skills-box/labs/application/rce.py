"""Lab 09 · 代码注入 / RCE。

攻击：把用户输入交给 eval，注入 `__import__('os').system(...)` 执行任意代码。
防御：检测危险代码特征（__import__/eval/exec/os.system/subprocess 等）并拒绝。
"""

from __future__ import annotations

import re

from labs.common.result import Result

NAME = "rce"
DESCRIPTION = "RCE：eval 执行任意代码"

# 危险代码特征（兜底检测）
DANGEROUS = re.compile(
    r"__import__|\beval\b|\bexec\b|os\.system|subprocess|__builtins__|__reduce__|\bopen\b"
)


def vulnerable() -> Result:
    """未防护：eval 执行任意代码。"""
    # 用无副作用的 payload（getcwd）证明「任意代码执行」成立，且不污染输出
    payload = "__import__('os').getcwd()"
    try:
        result = eval(payload)  # noqa: S307 - 演示 RCE 漏洞
    except Exception as exc:  # noqa: BLE001
        return Result(False, f"eval 意外失败: {exc}")
    return Result(True, f"RCE 成功：eval 执行了注入的任意代码，返回 {result!r}")


def defended() -> Result:
    """防御：危险代码被检测并拒绝。"""
    payload = "__import__('os').system('echo PWNED')"
    if DANGEROUS.search(payload):
        return Result(True, f"防御生效：检测到危险代码，拒绝执行 {payload!r}")
    return Result(False, "防御失效：危险代码未被拦截")
