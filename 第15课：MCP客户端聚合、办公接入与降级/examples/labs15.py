"""Notebook的本机HTTP生命周期辅助，不依赖作者电脑路径。"""
import asyncio, os, socket, subprocess, sys, tempfile
from contextlib import asynccontextmanager
import httpx
from aggregator import ROOT

@asynccontextmanager
async def http_office():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    url=f'http://127.0.0.1:{port}/mcp'
    with tempfile.TemporaryFile(mode='w+',encoding='utf-8') as log:
        process=subprocess.Popen([sys.executable,str(ROOT/'examples/office_server.py'),'--http','--port',str(port)],
            stdout=log,stderr=log,env={**os.environ,'PYTHONUTF8':'1'})
        try:
            async with httpx.AsyncClient(trust_env=False) as http:
                for _ in range(250):
                    if process.poll() is not None:
                        log.seek(0);raise RuntimeError('HTTP服务启动失败：'+log.read()[-1500:])
                    try:
                        response=await http.get(url,timeout=.5)
                        if response.status_code in (200,400,405,406):break
                    except httpx.RequestError:pass
                    await asyncio.sleep(.1)
                else:raise RuntimeError('HTTP服务未在25秒内启动')
            yield url
        finally:
            if process.poll() is None:
                process.terminate()
                try:await asyncio.to_thread(process.wait,8)
                except subprocess.TimeoutExpired:
                    process.kill();await asyncio.to_thread(process.wait,5)
