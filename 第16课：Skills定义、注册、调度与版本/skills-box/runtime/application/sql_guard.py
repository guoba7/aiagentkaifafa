"""SQL 注入防护。

实现流程：

    detect_sql_injection(value)
      ├─ _normalize()      转小写、压缩空白（绕过归一化）
      ├─ 扫描注释符          --  #  /* */
      ├─ 扫描恒真条件        '1'='1'  or 1=1
      ├─ 扫描堆叠查询        ;
      └─ 关键字匹配          union/select/or/and/drop/insert/… + 引号闭合

首选防御是参数化查询（见 parametrize_query 示例），
本模块的 detect 用于「无法参数化时的兜底拦截」。
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# 危险 SQL 关键字（转小写后匹配）
_KEYWORDS = re.compile(
    r"\b(union|select|insert|update|delete|drop|alter|truncate|"
    r"or|and|where|from|exec|execute|information_schema)\b"
)
# 注释符
_COMMENT = re.compile(r"--|#|/\*|\*/")
# 恒真条件：'1'='1'、1=1、or 1=1
_TAUTOLOGY = re.compile(r"'[^']*'\s*=\s*'[^']*'|\b\d+\s*=\s*\d+\b")
# 堆叠查询
_STACKED = re.compile(r";\s*\w")


@dataclass
class SqlDecision:
    allowed: bool
    reason: str = ""


def _normalize(value: str) -> str:
    """归一化：小写 + 压缩连续空白，降低编码/大小写混淆的绕过能力。"""
    return re.sub(r"\s+", " ", value.lower()).strip()


def detect_sql_injection(value: str) -> SqlDecision:
    """检测输入是否携带 SQL 注入特征。"""
    if not isinstance(value, str):
        return SqlDecision(False, "输入必须是字符串")

    norm = _normalize(value)

    if _COMMENT.search(norm):
        return SqlDecision(False, "检测到 SQL 注释符")
    if _TAUTOLOGY.search(norm):
        return SqlDecision(False, "检测到恒真条件（永真注入）")
    if _STACKED.search(norm):
        return SqlDecision(False, "检测到堆叠查询")
    if _KEYWORDS.search(norm):
        return SqlDecision(False, f"检测到 SQL 关键字: {value!r}")

    return SqlDecision(True)


def parametrize_query(sql: str, params: tuple) -> tuple[str, tuple]:
    """参数化查询示例：数据与代码分离，从根本上杜绝注入。

    返回 (sql_with_placeholders, params)。真实执行时应由驱动绑定参数，
    此处仅演示正确写法，不真正执行数据库。
    """
    return sql, params
