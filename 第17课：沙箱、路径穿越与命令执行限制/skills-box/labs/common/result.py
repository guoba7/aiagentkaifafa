"""实验室结果对象（harness 与各 lab 共享，避免循环导入）。"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Result:
    """一个实验步骤的结果。

    ok 的语义随阶段不同：
      - vulnerable(): ok=True 表示「攻击成功、漏洞被复现」
      - defended():  ok=True 表示「攻击被拦截、防御生效」
    detail 为人类可读的说明。
    """
    ok: bool
    detail: str = ""
