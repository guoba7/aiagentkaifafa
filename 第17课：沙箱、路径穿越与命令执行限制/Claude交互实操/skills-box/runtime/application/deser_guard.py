"""应用层反序列化守卫：只允许 JSON，显式拒绝不安全的反序列化格式。

原理
----
反序列化会把不可信字节还原为程序对象。``pickle``、``yaml``（不安全加载器）、
``marshal``、``shelve`` 等格式可在还原阶段触发任意代码执行或对象构造，因此
不能用于处理外部输入。本模块采用“格式白名单 + 危险特征启发式 + 异常兜底”：

- 格式白名单：仅允许 ``json``，其它格式默认拒绝；
- 显式黑名单：对 ``pickle`` / ``yaml`` / ``marshal`` / ``shelve`` 给出明确拒绝原因；
- 文本启发式：扫描 ``__import__``、``eval``、``exec``、``os.system``、
  ``subprocess``、``__reduce__`` 等危险特征；即便 JSON 本身不会执行代码，
  也能拦截明显恶意载荷并留下审计依据（启发式可能误报，属于纵深防御的一层）。

实现流程
--------
1. 规范化 ``fmt``（去空白、转小写），只接受 ``json``；
2. 将 ``bytes`` 按 UTF-8 解码为文本，解码失败直接拒绝；
3. 用正则依次扫描危险特征，命中即返回 ``DeserDecision(allowed=False, ...)``；
4. 调用 ``json.loads`` 解析，成功返回 ``DeserDecision(True, "", value)``；
   解析异常统一兜底为 ``allowed=False`` 与可读原因，不向上抛出解析器异常。
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Pattern, Tuple, Union

__all__ = [
    "DeserDecision",
    "ALLOWED_FORMATS",
    "BLOCKED_FORMATS",
    "DANGEROUS_PATTERNS",
    "safe_load",
]

ALLOWED_FORMATS = frozenset({"json"})
BLOCKED_FORMATS = frozenset({"pickle", "yaml", "marshal", "shelve"})

# (规则标签, 预编译正则)；使用词边界避免把 medieval/evaluate 等普通单词误判。
DANGEROUS_PATTERNS: Tuple[Tuple[str, Pattern[str]], ...] = (
    ("__import__", re.compile(r"__import__")),
    ("eval", re.compile(r"\beval\b", re.IGNORECASE)),
    ("exec", re.compile(r"\bexec\b", re.IGNORECASE)),
    ("os.system", re.compile(r"\bos\s*\.\s*system\b", re.IGNORECASE)),
    ("subprocess", re.compile(r"\bsubprocess\b", re.IGNORECASE)),
    ("__reduce__", re.compile(r"__reduce__")),
    ("__builtins__", re.compile(r"__builtins__")),
    ("__subclasses__", re.compile(r"__subclasses__")),
    ("__globals__", re.compile(r"__globals__")),
    ("open(", re.compile(r"\bopen\s*\(", re.IGNORECASE)),
)


@dataclass
class DeserDecision:
    """反序列化判定结果：allowed 为 False 时 reason 说明拒绝原因。"""

    allowed: bool
    reason: str = ""
    value: object = None


def safe_load(data: Union[str, bytes], fmt: str) -> DeserDecision:
    """安全加载 ``data``：仅接受 ``fmt='json'`` 且未命中危险特征时返回解析值。"""
    if not isinstance(fmt, str):
        return DeserDecision(False, "fmt 必须为字符串，仅允许 json")

    format_name = fmt.strip().lower()
    if format_name in BLOCKED_FORMATS:
        return DeserDecision(
            False,
            "禁止不安全的反序列化格式：{}（仅允许 json）".format(format_name),
        )
    if format_name not in ALLOWED_FORMATS:
        return DeserDecision(
            False,
            "不支持的反序列化格式：{!r}（仅允许 json）".format(fmt),
        )

    if isinstance(data, (bytes, bytearray, memoryview)):
        try:
            text = bytes(data).decode("utf-8")
        except UnicodeDecodeError as exc:
            return DeserDecision(False, "UTF-8 解码失败：{}".format(exc))
    elif isinstance(data, str):
        text = data
    else:
        return DeserDecision(False, "输入必须是 str 或 bytes")

    for label, pattern in DANGEROUS_PATTERNS:
        if pattern.search(text):
            return DeserDecision(
                False, "文本命中危险反序列化特征：{}".format(label)
            )

    try:
        value = json.loads(text)
    except (ValueError, TypeError, RecursionError) as exc:
        return DeserDecision(False, "JSON 解析失败：{}".format(exc))

    return DeserDecision(True, "", value)
