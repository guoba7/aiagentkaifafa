"""Python 3.11 / MCP Python SDK 1.28.0. stdio stdout must stay protocol-only."""
from __future__ import annotations
import argparse
import json
import logging
import queue
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import unquote
from pydantic import Field
from mcp.server.fastmcp import FastMCP

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT / 'workspace' / 'session-demo'
DB = ROOT / 'data' / 'orders.sqlite3'
TRUSTED_SCOPE = ('t-a', 'u-1')  # 本机教学登录态；生产应由服务端认证映射。
logging.basicConfig(level=logging.INFO)  # 默认 stderr，禁止 print 调试到 stdout。
log = logging.getLogger('lesson14')

class ReadPool:
    """固定2个只读连接；等待池500ms，SQL执行100ms。不是生产连接池实现。"""
    def __init__(self):
        self.pool = queue.Queue(maxsize=2)
        for _ in range(2):
            conn = sqlite3.connect(DB.resolve().as_uri() + '?mode=ro', uri=True,
                                   check_same_thread=False, timeout=0.2)
            conn.row_factory = sqlite3.Row
            conn.execute('PRAGMA query_only=ON')
            self.pool.put(conn)

    @contextmanager
    def connection(self):
        try:
            conn = self.pool.get(timeout=0.5)
        except queue.Empty as exc:
            raise RuntimeError('POOL_BUSY:连接池等待超时') from exc
        deadline = time.monotonic() + 0.1
        conn.set_progress_handler(lambda: int(time.monotonic() >= deadline), 100)
        try:
            yield conn
        finally:
            conn.set_progress_handler(None, 0)
            self.pool.put(conn)

POOL = None
def pool():
    global POOL
    if POOL is None:
        POOL = ReadPool()
    return POOL

def bounded_note(name: str) -> str:
    # 先解码再resolve，阻断../、绝对路径及指向根外的符号链接。
    candidate = (WORKSPACE / unquote(name)).resolve()
    if not candidate.is_relative_to(WORKSPACE.resolve()):
        raise ValueError('PATH_OUTSIDE_WORKSPACE')
    if candidate.suffix != '.txt' or not candidate.is_file():
        raise ValueError('RESOURCE_NOT_FOUND')
    with candidate.open('rb') as stream:
        raw = stream.read(4097)
    if len(raw) > 4096:
        raise ValueError('RESOURCE_TOO_LARGE')
    return raw.decode('utf-8')

def build_server(port=8765):
    mcp = FastMCP('Lesson14-ReadOnly', host='127.0.0.1', port=port,
                  json_response=True, stateless_http=True)

    @mcp.tool()
    def search_orders(
        keyword: Annotated[str, Field(min_length=1, max_length=40)],
        status: Literal['paid', 'pending', 'cancelled'],
        limit: Annotated[int, Field(strict=True, ge=1, le=10)] = 5,
    ) -> dict:
        """按商品关键词和状态查询当前教学登录用户订单；只读，不退款、不跨用户。关键词不能为空白，状态必须提供；缺信息先询问。最多返回10条，金额单位为分。"""
        if not keyword.strip():
            raise ValueError('EMPTY_KEYWORD')
        # LIKE通配符按字面处理。参数化只防SQL注入，不自动限制权限。
        escaped = keyword.strip().replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
        with pool().connection() as conn:
            rows = conn.execute('''SELECT order_id,product,status,amount_cents FROM orders
                WHERE tenant_id=? AND user_id=? AND status=?
                AND product LIKE ? ESCAPE '\\' ORDER BY order_id LIMIT ?''',
                (*TRUSTED_SCOPE, status, '%' + escaped + '%', limit + 1)).fetchall()
        log.info('search_orders scope=t-a/u-1 rows=%s', min(len(rows), limit))
        return {'ok': True, 'items': [dict(r) for r in rows[:limit]],
                'returned': min(len(rows), limit), 'truncated': len(rows) > limit,
                'currency': 'CNY', 'amount_unit': 'cent'}

    @mcp.tool()
    def summarize_orders(status: Literal['paid', 'pending', 'cancelled']) -> dict:
        """汇总当前教学登录用户指定状态的订单数量和金额；只读，金额单位为分。不代表全公司，也不执行发送。"""
        with pool().connection() as conn:
            row = conn.execute('''SELECT count(*) AS order_count,
              coalesce(sum(amount_cents),0) AS total_cents FROM orders
              WHERE tenant_id=? AND user_id=? AND status=?''', (*TRUSTED_SCOPE, status)).fetchone()
        return {'ok': True, **dict(row), 'currency': 'CNY', 'amount_unit': 'cent'}

    @mcp.resource('workspace://notes/{name}')
    def read_note(name: str) -> str:
        """读取当前教学会话工作根中的.txt资料，最多4096字节；URI不是授权凭证。"""
        return bounded_note(name)

    return mcp

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--transport', choices=['stdio', 'streamable-http'], default='stdio')
    parser.add_argument('--port', type=int, default=8765)
    args = parser.parse_args()
    build_server(args.port).run(transport=args.transport)
