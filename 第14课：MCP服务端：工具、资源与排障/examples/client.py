"""No model key required: a real MCP client, not a simulated JSON call."""
from __future__ import annotations
import argparse
import asyncio
import json
import os
import sys
import tempfile
import httpx
from urllib.parse import urlsplit
from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamablehttp_client

ROOT = Path(__file__).resolve().parents[1]

@asynccontextmanager
async def connected(transport='stdio', url='http://127.0.0.1:8765/mcp'):
    if transport == 'stdio':
        params = StdioServerParameters(command=sys.executable,
            args=[str(ROOT / 'examples' / 'server.py')],
            env={**os.environ, 'PYTHONUTF8': '1'})
        # Jupyter的sys.stderr是OutStream，没有系统fileno；为子进程单独提供真实文件。
        with tempfile.TemporaryFile(mode='w+', encoding='utf-8') as errlog:
            try:
                async with stdio_client(params, errlog=errlog) as (read, write):
                    async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=8)) as session:
                        await session.initialize()
                        yield session
            except BaseException:
                errlog.seek(0)
                tail=errlog.read()[-3000:]
                if tail:
                    print('服务端stderr（末尾）:', tail, file=sys.stderr)
                raise
    else:
        if urlsplit(url).hostname not in ('127.0.0.1', 'localhost', '::1'):
            raise ValueError('教学HTTP客户端仅连接本机；远程接入需另配认证与传输策略。')
        def local_http_client(headers=None, timeout=None, auth=None):
            # 仅对本机教学连接绕开环境代理，不修改学生系统代理配置。
            return httpx.AsyncClient(headers=headers, timeout=timeout, auth=auth,
                                     follow_redirects=True, trust_env=False)
        async with streamablehttp_client(url, timeout=timedelta(seconds=8),
                httpx_client_factory=local_http_client) as (read, write, _):
            async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=8)) as session:
                await session.initialize()
                yield session

def unpack(result):
    if result.isError:
        return {'isError': True, 'messages': [c.text for c in result.content if hasattr(c, 'text')]}
    if result.structuredContent is not None:
        return result.structuredContent
    return json.loads(next(c.text for c in result.content if hasattr(c, 'text')))

async def demo(transport='stdio', url='http://127.0.0.1:8765/mcp'):
    async with connected(transport, url) as session:
        tools = await session.list_tools()
        print('已发现工具:', [t.name for t in tools.tools])
        for name, arguments in [('search_orders', {'keyword':'耳机','status':'paid','limit':2}),
                                ('summarize_orders', {'status':'paid'})]:
            result = await session.call_tool(name, arguments)
            print(name, json.dumps(unpack(result), ensure_ascii=False))
        note = await session.read_resource('workspace://notes/course.txt')
        print('资源:', note.contents[0].text)

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--transport', choices=['stdio','http'], default='stdio')
    p.add_argument('--url', default='http://127.0.0.1:8765/mcp')
    args = p.parse_args()
    asyncio.run(demo(args.transport, args.url))
