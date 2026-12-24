from typing import Annotated, Literal
from mcp.server.fastmcp import FastMCP
from pydantic import Field
from contracts15 import OrderInput
from dataset15 import local_search

mcp=FastMCP('Lesson15-orders')

@mcp.tool()
def search_records(keyword: str, status: Literal['paid','pending','cancelled'],
                   limit: Annotated[int,Field(strict=True,ge=1,le=10)]=5) -> dict:
    """查固定教学登录用户的购买订单，只读。金额单位分；不查销售台账，不跨用户。"""
    args=OrderInput.model_validate(dict(keyword=keyword,status=status,limit=limit))
    return local_search(**args.model_dump())

if __name__=='__main__': mcp.run(transport='stdio')
