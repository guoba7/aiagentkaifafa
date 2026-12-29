"""第43页随堂练习：第三个只读知识库服务，故意保留同名 search_records。"""
from typing import Annotated
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from pydantic import Field, ValidationError
from kb_contract import KBInput
from dataset15 import VERSION

mcp = FastMCP('Lesson15-kb')

# 固定教学资料；只读白名单，不读取本机文件系统。
KB_DOCS = [
    dict(citation_id='KB-001', title='订单查询与授权边界',
         snippet='只读工具限定固定教学身份 t-a/u-1；不跨租户、不跨用户。'),
    dict(citation_id='KB-002', title='耳机售后与退换流程',
         snippet='已支付订单可在授权范围内查询；退货须走售后流程，不由MCP工具直接改写状态。'),
    dict(citation_id='KB-003', title='办公台账金额口径',
         snippet='台账金额以元为单位十进制字符串，聚合层换算为分并校验两位小数。'),
    dict(citation_id='KB-004', title='同名工具路由约定',
         snippet='多个服务都暴露search_records时必须使用服务前缀，裸名调用按歧义拒绝。'),
    dict(citation_id='KB-005', title='知识库引用规范',
         snippet='每条资料都有稳定citation_id，回答须能回溯到来源与引用编号。'),
]
BY_ID = {d['citation_id']: d for d in KB_DOCS}


@mcp.tool()
def search_records(query: str, top_k: Annotated[int, Field(strict=True, ge=1, le=10)] = 5,
                   doc_id: Annotated[str | None, Field(pattern=r'^KB-[0-9]{3}$')] = None) -> dict:
    """查固定教学知识库，返回标题、摘要与引用ID；只读，拒绝任意路径与SQL。"""
    validated = KBInput(query=query, top_k=top_k, doc_id=doc_id)
    rows = [dict(d) for d in KB_DOCS
            if (validated.doc_id is None or d['citation_id'] == validated.doc_id)
            and (validated.query in d['title'] or validated.query in d['snippet'])]
    return dict(items=[dict(title=r['title'], snippet=r['snippet'], citation_id=r['citation_id'])
                       for r in rows[:validated.top_k]],
                returned=min(len(rows), validated.top_k), truncated=len(rows) > validated.top_k,
                access='readonly', allowlist_only=True, dataset_version=VERSION)


# FastMCP 1.28 默认忽略函数签名之外的字段；服务端也用同一 KBInput 严格拒绝 path 等任意字段。
_original_call_tool = mcp._tool_manager.call_tool


async def _strict_call_tool(name, arguments, context=None, convert_result=False):
    if name == 'search_records':
        try:
            KBInput.model_validate(arguments)
        except ValidationError as exc:
            fields = ','.join(str(x['loc'][0]) for x in exc.errors())
            raise ToolError(f'INPUT_INVALID:禁止的字段或非法类型 [{fields}]') from exc
    return await _original_call_tool(name, arguments, context=context, convert_result=convert_result)


mcp._tool_manager.call_tool = _strict_call_tool


@mcp.resource('kb://docs/{doc_id}')
def read_doc(doc_id: str) -> str:
    """仅允许读取白名单内的教学资料ID，不接受路径或通配。"""
    if doc_id not in BY_ID:
        raise ValueError(f'PATH_OUTSIDE_ALLOWLIST: {doc_id}')
    return BY_ID[doc_id]['title'] + '\n' + BY_ID[doc_id]['snippet']


if __name__ == '__main__':
    mcp.run(transport='stdio')
