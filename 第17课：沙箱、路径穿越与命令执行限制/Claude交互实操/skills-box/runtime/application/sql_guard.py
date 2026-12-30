"""应用层 SQL 注入守卫：危险特征检测与参数化查询演示。

原理
----
SQL 注入的根因是“数据被当作 SQL 代码解析”。可靠的做法是**参数化查询**：
SQL 文本只保留占位符（如 ``?``），用户数据作为独立参数绑定，数据库驱动负责
转义与类型处理，数据永远不会改变 SQL 语法结构。本模块的 ``detect_sql_injection``
只是基于规则的输入检测（纵深防御与教学演示），用于识别注释符、恒真条件、
堆叠查询与危险关键字；它不是完整 SQL 解析器，可能对包含关键字的正常文本
产生误报，不能替代参数化查询与最小权限数据库账户。

实现流程
--------
1. ``_normalize(value)``：转小写并压缩空白，统一后续规则匹配；
2. ``detect_sql_injection(value)`` 依次检测：
   - SQL 注释符：``--``、``#``、``/*``、``*/``；
   - 恒真条件：``'1'='1'``、``1=1``（允许空白）；
   - 堆叠查询：``;`` 后跟单词字符/语句（``; \\w``）；
   - 危险 SQL 关键字：``union/select/insert/update/delete/drop/alter/truncate/
     or/and/where/from/exec/execute/information_schema``。
   命中任一规则立即返回 ``SqlDecision(allowed=False, reason=...)``；全部通过返回
   ``SqlDecision(True, "")``；
3. ``parametrize_query(sql, params)`` 只演示参数化查询的返回形式
   ``(sql, tuple(params))``：SQL 保留 ``?`` 占位符，参数独立传元组，不真正执行
   数据库；占位符数量与参数数量不一致时抛出 ``ValueError``。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Sequence, Tuple

__all__ = [
    "SqlDecision",
    "COMMENT_TOKENS",
    "DANGEROUS_KEYWORDS",
    "detect_sql_injection",
    "parametrize_query",
]

COMMENT_TOKENS: Tuple[str, ...] = ("--", "#", "/*", "*/")

DANGEROUS_KEYWORDS: Tuple[str, ...] = (
    "union",
    "select",
    "insert",
    "update",
    "delete",
    "drop",
    "alter",
    "truncate",
    "or",
    "and",
    "where",
    "from",
    "exec",
    "execute",
    "information_schema",
)

_TAUTOLOGY_PATTERNS = (
    (
        "'1'='1'",
        re.compile(r"'\s*1\s*'\s*=\s*'\s*1\s*'?(?![0-9a-z_])"),
    ),
    (
        "1=1",
        re.compile(r"(?<![0-9a-z_])1\s*=\s*1(?![0-9a-z_])"),
    ),
)

# 分号后允许空白，再跟单词字符（例如 `1; drop table users`、`1;drop`）。
_STACKED_QUERY_RE = re.compile(r";\s*\w")

# 按关键字长度降序构造，避免 exec 抢先匹配 execute 的前缀；两侧要求词边界。
_DANGEROUS_KEYWORD_RE = re.compile(
    r"\b(?:{})\b".format(
        "|".join(sorted(DANGEROUS_KEYWORDS, key=len, reverse=True))
    )
)


@dataclass
class SqlDecision:
    """SQL 输入判定：allowed=True 表示未命中规则；False 表示拒绝及原因。"""

    allowed: bool
    reason: str = ""


def _normalize(value: str) -> str:
    """转小写并压缩空白；非字符串返回空串（由调用方按默认拒绝处理）。"""
    if not isinstance(value, str):
        return ""
    return re.sub(r"\s+", " ", value.strip()).lower()


def detect_sql_injection(value: str) -> SqlDecision:
    """按注释符 → 恒真条件 → 堆叠查询 → 危险关键字的顺序检测 SQL 注入特征。"""
    if not isinstance(value, str):
        return SqlDecision(False, "输入不是字符串")

    normalized = _normalize(value)

    for token in COMMENT_TOKENS:
        if token in normalized:
            return SqlDecision(False, "检测到 SQL 注释符：{}".format(token))

    for label, pattern in _TAUTOLOGY_PATTERNS:
        if pattern.search(normalized):
            return SqlDecision(False, "检测到恒真条件：{}".format(label))

    stacked = _STACKED_QUERY_RE.search(normalized)
    if stacked:
        return SqlDecision(
            False, "检测到堆叠查询片段：{!r}".format(stacked.group(0))
        )

    keyword = _DANGEROUS_KEYWORD_RE.search(normalized)
    if keyword:
        return SqlDecision(
            False,
            "检测到危险 SQL 关键字：{}".format(keyword.group(0).upper()),
        )

    return SqlDecision(True, "")


def parametrize_query(
    sql: str, params: Sequence[object]
) -> Tuple[str, Tuple[object, ...]]:
    """演示参数化查询：返回 ``(带 ? 占位符的 SQL, 参数元组)``，不执行数据库。

    原理：SQL 模板与参数分离传递，数据库驱动把参数作为字面量绑定，数据不会
    被解析为 SQL 语法。实现流程：校验 SQL 非空、``params`` 为非字符串可迭代
    对象，转成元组后核对 ``?`` 数量，一致则返回该二元组。
    """
    if not isinstance(sql, str) or not sql.strip():
        raise ValueError("sql 必须是非空字符串")
    if params is None or isinstance(params, (str, bytes, bytearray)):
        raise TypeError("params 必须是非字符串的可迭代对象")
    try:
        param_tuple = tuple(params)
    except TypeError as exc:
        raise TypeError("params 必须是非字符串的可迭代对象") from exc

    if sql.count("?") != len(param_tuple):
        raise ValueError("SQL 中 ? 占位符数量与参数数量不一致")

    return sql, param_tuple
