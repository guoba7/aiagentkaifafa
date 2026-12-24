import argparse
from typing import Annotated
from pydantic import Field
from mcp.server.fastmcp import FastMCP
from contracts15 import OfficeInput
from dataset15 import OFFICE, VERSION

p=argparse.ArgumentParser()
p.add_argument('--http',action='store_true')
p.add_argument('--port',type=int,default=8765)
args=p.parse_args() if __name__=='__main__' else p.parse_args([])
mcp=FastMCP('Lesson15-office',host='127.0.0.1',port=args.port)

@mcp.tool()
def search_records(query: str, top_k: Annotated[int,Field(strict=True,ge=1,le=10)]=5) -> dict:
    """查授权教学销售台账，只读；不是个人购买订单。amount_yuan为元的十进制字符串。"""
    validated=OfficeInput(query=query,top_k=top_k)
    rows=[dict(r) for r in OFFICE if validated.query in r['product']]
    return dict(rows=rows[:top_k], sheet='sales-demo', currency='CNY',
                amount_unit='yuan', truncated=len(rows)>top_k, dataset_version=VERSION)

if __name__=='__main__':mcp.run(transport='streamable-http' if args.http else 'stdio')
