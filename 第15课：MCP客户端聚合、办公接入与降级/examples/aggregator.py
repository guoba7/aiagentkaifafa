"""应用侧聚合策略；命名空间与降级不是MCP自动提供的功能。"""
from __future__ import annotations
import asyncio
from contextlib import AsyncExitStack, asynccontextmanager
from datetime import timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
import json, os, sys, tempfile, time
import httpx
from pydantic import ValidationError
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamablehttp_client
from contracts15 import OrderInput, OfficeInput, UnifiedInput
from dataset15 import local_search

ROOT=Path(__file__).resolve().parents[1]

def fail(code,layer='application',**extra):
    return dict(ok=False,error=dict(code=code,layer=layer,**extra))

def unpack(result):
    if result.isError: return fail('UPSTREAM_TOOL_ERROR','tool')
    if result.structuredContent is not None:return result.structuredContent
    return json.loads(next(c.text for c in result.content if hasattr(c,'text')))

@asynccontextmanager
async def connection(service, url=None, script=None):
    if url:
        # URL只来自应用配置；此教学入口只接受本机。
        from urllib.parse import urlsplit
        if urlsplit(url).hostname not in ('localhost','127.0.0.1','::1'):
            raise ValueError('本课HTTP入口仅限本机')
        def factory(headers=None,timeout=None,auth=None):
            return httpx.AsyncClient(headers=headers,timeout=timeout,auth=auth,
                                     trust_env=False,follow_redirects=True)
        async with streamablehttp_client(url,httpx_client_factory=factory) as (r,w,_):
            async with ClientSession(r,w,read_timeout_seconds=timedelta(seconds=15)) as s:
                await s.initialize();yield s
    else:
        params=StdioServerParameters(command=sys.executable,
            args=[str(script or ROOT/'examples'/f'{service}_server.py')],
            env={**os.environ,'PYTHONUTF8':'1'})
        # Jupyter stderr没有fileno，子进程日志使用真实文件，退出时由上下文关闭。
        with tempfile.TemporaryFile(mode='w+',encoding='utf-8') as log:
            async with stdio_client(params,errlog=log) as (r,w):
                async with ClientSession(r,w,read_timeout_seconds=timedelta(seconds=15)) as s:
                    await s.initialize();yield s

class Aggregator:
    """示例固定只读工具白名单；不提供任意URL、shell或用户可写路由。"""
    def __init__(self,office_url=None,orders_script=None,*,services=('orders','office'),contracts=None):
        # 默认服务列表与合同不变；新增服务须显式声明服务名与严格输入合同。
        self.office_url=office_url;self.orders_script=orders_script
        self.services=tuple(services);self.contracts={'orders':OrderInput,'office':OfficeInput,**(contracts or {})}
        self.allowed_routes=frozenset(('orders.search_records','office.search_records')) | frozenset(
            f'{service}.search_records' for service in (contracts or {}))
        self.sessions={};self.tasks={};self.routes={};self.health={};self.diagnostics={}
        self.business_calls=0

    async def _worker(self,service,queue,ready):
        # 一个服务一个拥有者任务：进入与退出MCP上下文都在这里完成。
        try:
            async with connection(service,self.office_url if service=='office' else None,
                    self.orders_script if service=='orders' else None) as session:
                tools=(await session.list_tools()).tools
                for tool in tools:
                    if tool.name=='search_records':
                        key=f'{service}.{tool.name}'
                        if key in self.routes:raise ValueError('DUPLICATE_ROUTE')
                        self.routes[key]=dict(service=service,original=tool.name,
                            description=tool.description,inputSchema=tool.inputSchema)
                self.health[service]='connected'
                ready.set_result(True)
                while True:
                    request=await queue.get()
                    if request is None:break
                    original,args,future=request
                    if future.cancelled():continue
                    try:
                        result=await session.call_tool(original,args)
                        if not future.done():future.set_result(result)
                    except Exception as error:
                        if not future.done():future.set_exception(error)
        except Exception as error:
            self.health[service]='unavailable'
            self.diagnostics[service]=type(error).__name__
            if not ready.done():ready.set_result(False)

    async def __aenter__(self):
        try:
            for service in self.services:
                queue=asyncio.Queue();ready=asyncio.get_running_loop().create_future()
                task=asyncio.create_task(self._worker(service,queue,ready))
                self.tasks[service]=task
                if await ready:self.sessions[service]=queue
                else:await task
            return self
        except BaseException:
            await self.__aexit__(None,None,None);raise

    async def disconnect(self,service):
        queue=self.sessions.pop(service,None)
        task=self.tasks.pop(service,None)
        if queue is not None and task is not None and not task.done():
            await queue.put(None)
        if task is not None:await task
        self.health[service]='offline'

    async def __aexit__(self,*exc):
        for service in reversed(list(self.tasks)):
            await self.disconnect(service)

    async def call(self,name,arguments,*,allow_fallback=True,timeout=5):
        candidates=[key for key in self.routes if key.split('.',1)[1]==name]
        if '.' not in name:
            if len(candidates)>1:return fail('TOOL_NAME_AMBIGUOUS','routing',candidates=candidates)
            return fail('QUALIFIED_NAME_REQUIRED','routing')
        if name not in self.allowed_routes:
            return fail('UNKNOWN_TOOL','routing')
        service,original=name.split('.',1)
        model=self.contracts[service]
        try:validated=model.model_validate(arguments).model_dump()
        except ValidationError as e:
            return fail('INPUT_INVALID','validation',fields=[str(x['loc'][0]) for x in e.errors()])
        if service not in self.sessions:
            if service=='orders' and allow_fallback:
                data=local_search(**validated)
                return dict(ok=True,source='local_readonly',tool=name,degraded=True,data=data,
                            notice='订单MCP不可用，返回固定教学只读数据，非实时生产订单。')
            return fail('SERVICE_UNAVAILABLE','connection',source=service)
        start=time.monotonic();self.business_calls+=1
        try:
            # ClientSession本身也有请求超时；外层只约束当前等待，不保证远端硬停止。
            future=asyncio.get_running_loop().create_future()
            await self.sessions[service].put((original,validated,future))
            raw=await asyncio.wait_for(future,timeout=timeout)
            if raw.isError:return fail('UPSTREAM_TOOL_ERROR','tool',source=service)
            return dict(ok=True,source=service,tool=name,degraded=False,data=unpack(raw),
                        elapsed_ms=round((time.monotonic()-start)*1000,2))
        except TimeoutError:
            return fail('TIMEOUT','transport',source=service)
        except Exception:
            # 不捕获所有异常后自动返回“成功备用数据”；先保留不确定失败。
            return fail('UPSTREAM_UNAVAILABLE','transport',source=service)

    async def search(self,target,raw):
        """统一入口只做显式映射；target由应用/模型选择，必须在白名单中。"""
        try:args=UnifiedInput.model_validate(raw)
        except ValidationError:return fail('INPUT_INVALID','validation')
        if target=='orders':
            return await self.call('orders.search_records',dict(keyword=args.query,status='paid',limit=args.top_k))
        if target=='office':
            result=await self.call('office.search_records',dict(query=args.query,top_k=args.top_k))
            if result['ok']:
                try:result['normalized']=normalize_office(result['data'])
                except (ValueError,KeyError,InvalidOperation,TypeError):
                    return fail('ADAPTER_MISMATCH','adapter',source='office')
            return result
        if target=='kb':
            # 第43页练习：显式映射到新增只读服务，不开放任意工具名或路径。
            return await self.call('kb.search_records',dict(query=args.query,top_k=args.top_k))
        return fail('UNKNOWN_TARGET','routing')

def normalize_office(data):
    if data['currency']!='CNY' or data['amount_unit']!='yuan':raise ValueError('UNIT_MISMATCH')
    normalized=[]
    for row in data['rows']:
        if not isinstance(row['amount_yuan'],str):raise ValueError('DECIMAL_STRING_REQUIRED')
        yuan=Decimal(row['amount_yuan'])
        if not yuan.is_finite() or yuan<0 or yuan*100!=(yuan*100).to_integral_value():
            raise ValueError('INVALID_CENTS')
        normalized.append(dict(row=row['row'],product=row['product'],amount_cents=int(yuan*100),
                               source_unit='yuan',source_value=row['amount_yuan']))
    return dict(items=normalized,amount_unit='cent',currency='CNY',sheet=data['sheet'])

def recovery_policy(code,*,refreshed=False,remaining=5,retry_after=1):
    """确定性策略演示，不调用真实办公OAuth。"""
    if code=='TOKEN_EXPIRED':return 'REAUTHORIZE' if refreshed else 'REFRESH_ONCE'
    if code=='RATE_LIMITED':return 'WAIT_WITHIN_BUDGET' if retry_after<remaining else 'STOP_RATE_LIMIT'
    if code=='TIMEOUT':return 'STOP_TIMEOUT'
    return 'STOP'

def snapshot_allowed(observed_at,now,ttl=60):
    return 0<=now-observed_at<=ttl

def user_message(result):
    if result['ok']:
        if result.get('degraded'):return '实时服务暂不可用；以下来自固定教学只读数据。'
        return f"查询成功，来源：{result['source']}。"
    code=result['error']['code']
    return {'TOOL_NAME_AMBIGUOUS':'请明确查询订单还是办公台账。',
            'SERVICE_UNAVAILABLE':'当前无法完成可信查询，请稍后重试。',
            'INPUT_INVALID':'查询条件有误，请检查参数。','TIMEOUT':'查询超时，暂时无法确认结果。'
            }.get(code,'查询未完成，请稍后重试。')

async def demo():
    async with Aggregator() as app:
        print('路由：',list(app.routes))
        print(json.dumps(await app.search('orders',dict(query='耳机',top_k=2)),ensure_ascii=False,indent=2))
        print(json.dumps(await app.search('office',dict(query='耳机',top_k=2)),ensure_ascii=False,indent=2))
        await app.disconnect('orders')
        print(json.dumps(await app.search('orders',dict(query='耳机',top_k=2)),ensure_ascii=False,indent=2))

if __name__=='__main__':asyncio.run(demo())
