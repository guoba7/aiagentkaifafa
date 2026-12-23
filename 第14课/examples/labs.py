"""Reusable real MCP experiments; notebook uses top-level await."""
import asyncio
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
from client import connected, unpack, ROOT

async def discovery():
    async with connected() as session:
        listed = await session.list_tools()
        assert {t.name for t in listed.tools} == {'search_orders','summarize_orders'}
        tool = next(t for t in listed.tools if t.name=='search_orders')
        props = tool.inputSchema['properties']
        assert props['limit']['maximum']==10 and props['limit']['minimum']==1
        assert 'tenant_id' not in props and 'user_id' not in props
        assert props['status']['enum']==['paid','pending','cancelled']
        templates = await session.list_resource_templates()
        assert len(templates.resourceTemplates)==1
        return {'tools':[t.model_dump(mode='json') for t in listed.tools],
                'resource_templates':[t.model_dump(mode='json') for t in templates.resourceTemplates]}

async def query_cases(transport='stdio', url='http://127.0.0.1:8765/mcp'):
    report = {}
    async with connected(transport,url) as session:
        req={'keyword':'耳机','status':'paid','limit':2}
        result=await session.call_tool('search_orders',req)
        assert not result.isError
        data=unpack(result)
        assert data['returned']==2 and data['truncated'] is True
        assert {r['order_id'] for r in data['items']}=={'O-101','O-102'}
        report['normal']=data
        whole=unpack(await session.call_tool('search_orders',{**req,'limit':10}))
        assert {r['order_id'] for r in whole['items']}=={'O-101','O-102','O-103'}
        assert not whole['truncated']
        report['scope_isolation']=True
        summary=unpack(await session.call_tool('summarize_orders',{'status':'paid'}))
        assert summary['order_count']==3 and summary['total_cents']==55700
        report['summary']=summary
        for key,change in [('limit_range',{'limit':1000}),('strict_type',{'limit':'5'}),
                           ('blank',{'keyword':'   '}),('bad_status',{'status':'done'})]:
            error=await session.call_tool('search_orders',{**req,**change})
            assert error.isError,(key,error)
            report[key]=unpack(error)
        missing=await session.call_tool('search_orders',{'keyword':'耳机'})
        assert missing.isError
        report['missing_required']=True
        unknown=await session.call_tool('not_a_tool',{})
        assert unknown.isError
        report['unknown_tool']=True
        empty=unpack(await session.call_tool('search_orders',{**req,'keyword':'不存在商品'}))
        assert empty['returned']==0 and not empty['truncated']
        report['empty_is_success']=True
        literal=unpack(await session.call_tool('search_orders',{**req,'keyword':'%'}))
        assert literal['returned']==0
        report['like_wildcard_literal']=True
    return report

async def resources():
    from server import bounded_note, WORKSPACE, pool
    report={}
    async with connected() as session:
        note=await session.read_resource('workspace://notes/course.txt')
        assert '第14课' in note.contents[0].text
        report['protocol_read']=True
        for name in ['missing.txt','..%2Fsecret.txt']:
            try:
                await session.read_resource('workspace://notes/'+name)
            except Exception as exc:
                report[name]=type(exc).__name__
            else:
                raise AssertionError('unsafe resource accepted: '+name)
    for name in ['../secret.txt','..%2Fsecret.txt',str(ROOT/'README.md'), '../session-demo-evil/file.txt']:
        try:bounded_note(name)
        except ValueError:pass
        else:raise AssertionError(name)
    report['traversal_rejected']=True
    # 大文件只放在教学根中并于finally删除，不触碰学生原文件。
    fd,filename=tempfile.mkstemp(suffix='.txt',dir=WORKSPACE)
    try:
        with os.fdopen(fd,'wb') as stream:stream.write(b'x'*4097)
        try:bounded_note(Path(filename).name)
        except ValueError as exc:assert str(exc)=='RESOURCE_TOO_LARGE'
        else:raise AssertionError('oversize accepted')
    finally:Path(filename).unlink(missing_ok=True)
    report['size_rejected']=True
    conn=pool().pool.get()
    try:
        try:conn.execute("DELETE FROM orders")
        except Exception as exc:
            import sqlite3
            assert isinstance(exc,sqlite3.OperationalError)
        else:raise AssertionError('write accepted')
    finally:pool().pool.put(conn)
    report['db_readonly']=True
    # 强制一个运行很久的SQL，证明进度处理器生效，而非只设置了一个数字。
    import sqlite3
    try:
        with pool().connection() as conn:
            conn.execute('WITH RECURSIVE n(x) AS (VALUES(1) UNION ALL SELECT x+1 FROM n WHERE x<100000000) SELECT sum(x) FROM n').fetchone()
    except sqlite3.OperationalError as exc:assert 'interrupt' in str(exc)
    else:raise AssertionError('SQL deadline not enforced')
    report['sql_deadline']=True
    held=[pool().pool.get(),pool().pool.get()]
    try:
        try:
            with pool().connection():pass
        except RuntimeError as exc:assert 'POOL_BUSY' in str(exc)
        else:raise AssertionError('pool wait was unlimited')
    finally:
        for conn in held:pool().pool.put(conn)
    report['pool_wait_limit']=True
    assert pool().pool.qsize()==2
    report['connections_returned']=True
    return report

async def http_lab():
    # 系统挑选端口仍存在极小竞争窗口；若占用会给出启动失败，不无限等待。
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    log=tempfile.TemporaryFile(mode='w+b')
    proc=subprocess.Popen([sys.executable,str(ROOT/'examples/server.py'),
        '--transport','streamable-http','--port',str(port)],
        stdout=log,stderr=log,env={**os.environ,'PYTHONUTF8':'1'})
    try:
        for _ in range(100):
            if proc.poll() is not None:
                log.seek(0);raise RuntimeError(log.read().decode('utf-8',errors='replace')[-3000:])
            try:
                reader,writer=await asyncio.open_connection('127.0.0.1',port)
                writer.close();await writer.wait_closed();break
            except OSError:await asyncio.sleep(0.1)
        else:raise RuntimeError('HTTP服务10秒内未监听成功')
        result=await query_cases('http',f'http://127.0.0.1:{port}/mcp')
        async with connected('http',f'http://127.0.0.1:{port}/mcp') as session:
            note=await session.read_resource('workspace://notes/course.txt')
            assert '第14课' in note.contents[0].text
        result['http_resource']=True
        return result
    finally:
        proc.terminate()
        try:proc.wait(timeout=5)
        except subprocess.TimeoutExpired:proc.kill();proc.wait(timeout=5)
        log.close()

async def run_all():
    report={'discovery':await discovery(),'stdio':await query_cases(),
            'resources':await resources(),'http':await http_lab()}
    (ROOT/'.build/integration-results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print('真实MCP: stdio / HTTP / Schema / 数据范围 / 资源 / SQL超时 / 连接池 断言通过')
    return report

if __name__=='__main__':asyncio.run(run_all())
