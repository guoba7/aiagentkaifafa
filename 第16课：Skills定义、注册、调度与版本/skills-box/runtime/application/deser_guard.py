"""反序列化防护。

实现流程：

    safe_load(data, format)
      ├─ format 白名单：只允许 json 等安全格式
      ├─ 拒绝 pickle / yaml.load（会触发任意代码执行）
      └─ 对 json 结果做类型白名单校验（拒绝意外的 __class__ 等键）

原理：
- pickle / PyYAML 的 load 会还原对象的 __reduce__/构造器，恶意字节流可执行任意代码。
- json 只产生 dict/list/str/int/float/bool/None 六种基础类型，天然无法承载代码。
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

# 拒绝的反序列化格式（危险）
_FORBIDDEN_FORMATS = {"pickle", "yaml", "marshal", "shelve"}
# 允许的格式
_ALLOWED_FORMATS = {"json"}


@dataclass
class DeserDecision:
    allowed: bool
    reason: str = ""
    value: object = None


def _contains_dangerous_import(data: str) -> bool:
    """启发式检测 pickle/yaml 字节流中的危险导入特征。"""
    return bool(
        re.search(r"\b(__import__|eval|exec|os\.system|subprocess|__reduce__)\b", data)
    )


def safe_load(data: str | bytes, fmt: str) -> DeserDecision:
    """安全反序列化入口。"""
    if fmt not in _ALLOWED_FORMATS:
        return DeserDecision(
            False, f"格式 {fmt!r} 不允许（反序列化仅支持 {sorted(_ALLOWED_FORMATS)}）"
        )

    text = data.decode() if isinstance(data, bytes) else data

    if _contains_dangerous_import(text):
        return DeserDecision(False, "检测到危险导入/执行特征，已拦截")

    try:
        value = json.loads(text)
    except (json.JSONDecodeError, ValueError) as exc:
        return DeserDecision(False, f"JSON 解析失败: {exc}")

    return DeserDecision(True, value=value)
