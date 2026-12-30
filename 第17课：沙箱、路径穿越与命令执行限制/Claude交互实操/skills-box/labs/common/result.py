"""实验结果值对象。

``ok`` 的含义随实验阶段变化，阅读和编写实验时必须区分：

- ``vulnerable()`` 阶段：``ok=True`` 表示攻击成功（漏洞被成功复现）；
  ``ok=False`` 表示攻击没有成功（基线不成立，不能据此验证防御）。
- ``defended()`` 阶段：``ok=True`` 表示防御生效（攻击被拦截、越界被拒绝）；
  ``ok=False`` 表示防御失效（攻击仍然达成目标）。

``detail`` 保存可读证据、拦截原因或异常信息，用于课堂展示与排查；它不参与
PASS/FAIL 判定，判定只看 ``ok``。
"""

from __future__ import annotations

from dataclasses import dataclass

__all__ = ["Result"]


@dataclass
class Result:
    """单个实验阶段的判定结果与证据。"""

    ok: bool
    detail: str = ""
