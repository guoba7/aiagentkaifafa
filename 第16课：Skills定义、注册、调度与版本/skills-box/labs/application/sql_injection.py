"""Lab 08 · SQL 注入。

攻击：把用户输入拼进 SQL，注入 `' OR '1'='1'--` 使条件恒真返回全表。
防御：sql_guard.detect_sql_injection 检测注释符/恒真条件/关键字。
"""

from __future__ import annotations

from labs.common.result import Result
from runtime.application.sql_guard import detect_sql_injection

NAME = "sql-injection"
DESCRIPTION = "SQL 注入：字符串拼接构造恒真条件"


def _build_naive_query(user_input: str) -> str:
    """漏洞实现：直接字符串拼接 SQL。"""
    return f"SELECT * FROM users WHERE name = '{user_input}'"


def vulnerable() -> Result:
    """未防护：注入使条件恒真。"""
    query = _build_naive_query("' OR '1'='1'--")
    return Result(True, f"拼接后的查询被篡改：{query!r}（恒真，返回全表）")


def defended() -> Result:
    """防御：注入载荷被检测拦截。"""
    decision = detect_sql_injection("' OR '1'='1'--")
    if not decision.allowed:
        return Result(True, f"防御生效：{decision.reason}")
    return Result(False, "防御失效：SQL 注入未被拦截")
