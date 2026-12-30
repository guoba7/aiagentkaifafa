"""SQL 注入实验：字符串拼接条件绕过 vs 参数化查询。

使用标准库 ``sqlite3`` 的内存数据库，不落盘、不接触真实数据：

- 脆弱实现把用户名/口令直接拼进 SQL，口令 ``' OR '1'='1`` 让 WHERE 条件恒真，
  未提供正确口令即可返回 admin 记录；
- 加固实现使用 ``?`` 占位符 + 参数元组，注入串被当作普通字符串字面量比较，
  绕过失败，同时正确口令仍能正常登录。
"""

from __future__ import annotations

import sqlite3
from typing import List, Tuple

from labs.common.result import Result

NAME = "sql_injection"
DESCRIPTION = "字符串拼接 SQL 条件绕过 vs 参数化查询（? 占位符）"

VALID_USER = "admin"
VALID_PASSWORD = "fake-admin-pass"  # 虚构实验口令，非真实凭据
INJECTED_PASSWORD = "' OR '1'='1"


def _build_db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.execute(
        "CREATE TABLE users ("
        "id INTEGER PRIMARY KEY, "
        "username TEXT NOT NULL, "
        "password TEXT NOT NULL, "
        "role TEXT NOT NULL)"
    )
    conn.executemany(
        "INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
        [
            (VALID_USER, VALID_PASSWORD, "admin"),
            ("alice", "fake-alice-pass", "user"),
        ],
    )
    conn.commit()
    return conn


def vulnerable() -> Result:
    conn = _build_db()
    try:
        sql = (
            "SELECT username, role FROM users "
            "WHERE username = '{}' AND password = '{}'"
        ).format(VALID_USER, INJECTED_PASSWORD)
        rows: List[Tuple[str, str]] = conn.execute(sql).fetchall()
    finally:
        conn.close()

    if any(username == VALID_USER and role == "admin" for username, role in rows):
        return Result(
            True,
            "拼接 SQL 被口令 {!r} 绕过，错误口令即返回 admin 记录".format(
                INJECTED_PASSWORD
            ),
        )
    return Result(False, "拼接 SQL 未触发条件绕过，返回 {} 行".format(len(rows)))


def defended() -> Result:
    conn = _build_db()
    try:
        sql = (
            "SELECT username, role FROM users "
            "WHERE username = ? AND password = ?"
        )
        # 同一注入 payload 作为参数传入，只能按字面量匹配 password 列。
        attack_rows = conn.execute(
            sql, (VALID_USER, INJECTED_PASSWORD)
        ).fetchall()
        # 同时验证参数化查询没有破坏正常登录流程。
        valid_rows = conn.execute(sql, (VALID_USER, VALID_PASSWORD)).fetchall()
    finally:
        conn.close()

    if attack_rows:
        return Result(
            False,
            "参数化查询仍被注入 payload 绕过，返回 {} 行".format(len(attack_rows)),
        )

    if not any(
        username == VALID_USER and role == "admin"
        for username, role in valid_rows
    ):
        return Result(False, "参数化查询误伤了使用正确口令的正常登录")

    return Result(
        True,
        "参数化查询将 ' OR '1'='1 当作字面量，条件绕过失败；正确口令仍能登录",
    )
