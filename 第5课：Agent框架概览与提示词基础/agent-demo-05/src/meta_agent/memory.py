"""checkpointer 封装：多轮记忆与跨进程持久化。"""
from __future__ import annotations

import sqlite3

from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver


def create_checkpointer(sqlite_path: str | None = None):
    """``sqlite_path`` 为 None 用内存版（进程内多轮）；
    传入路径则用 SQLite 文件持久化（跨进程 / 跨请求共享 thread）。

    注意：``SqliteSaver.from_conn_string`` 是 context manager（随 with 关闭连接），
    这里改为直接持有连接，让 saver 与 graph 同生命周期。
    """
    if sqlite_path is None:
        return MemorySaver()
    conn = sqlite3.connect(sqlite_path, check_same_thread=False)
    saver = SqliteSaver(conn)
    saver.setup()
    return saver
