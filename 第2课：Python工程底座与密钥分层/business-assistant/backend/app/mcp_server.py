"""MCP 服务器：把业务工具以 MCP 协议暴露给外部应用（第 8 课「跨应用复用」）。

设计原理（为什么用 MCP）：
第 8 课的核心诉求是「同一套工具，既被本项目 LangGraph 用，也能被外部应用（Claude
Desktop、其他 Agent 等）复用」。MCP（Model Context Protocol）就是干这个的开放标准：
通过 JSON-RPC 2.0 over stdio，一个 MCP 客户端即可发现并调用本服务暴露的工具。

这里实现一个「最小可用」的 MCP 服务器（不引第三方 mcp 包，讲清协议本身）：
- initialize：协商协议版本与能力（声明 tools capability）。
- tools/list：返回工具清单（复用 core/tools.py 的同一份 schema，一处定义处处复用）。
- tools/call：执行工具（写工具会落审计，复用 auth/audit + tracing）。

启动方式（供 MCP 客户端配置）：
    python -m app.mcp_server
客户端把本命令注册为 MCP stdio server 后，即可调用 place_order / update_customer /
schedule_appointment 三个工具——这正是「跨应用复用」：工具定义一处维护，多个宿主复用。
"""
import asyncio
import json
import sys

from app.core.tools import TOOLS, execute_tool
from app.auth import audit

PROTOCOL_VERSION = "2024-11-05"
SERVER_NAME = "business-assistant"
SERVER_VERSION = "0.1.0"


def _tool_listing(t: dict) -> dict:
    """把内部工具定义转成 MCP Tool 结构（name/description/inputSchema）。"""
    return {
        "name": t["name"],
        "description": t["description"],
        "inputSchema": t["parameters"],
    }


def _rpc_result(req_id, result) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _rpc_error(req_id, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def handle_request(req: dict) -> dict:
    """分发一个 JSON-RPC 请求，返回响应（不含 notifications，那些无需响应）。"""
    method = req.get("method")
    req_id = req.get("id")
    params = req.get("params") or {}

    if method == "initialize":
        return _rpc_result(req_id, {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
        })

    if method == "tools/list":
        return _rpc_result(req_id, {"tools": [_tool_listing(t) for t in TOOLS]})

    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        tool = next((t for t in TOOLS if t["name"] == name), None)
        if tool is None:
            return _rpc_error(req_id, -32602, f"未知工具：{name}")
        result_text = execute_tool(name, args)
        # 异步审计落库：MCP 调用写工具同样留痕（与 HTTP 路径一致）。
        asyncio.get_event_loop().run_until_complete(
            audit.log("mcp_tool_called", None, {"tool": name, "args": args})
        )
        return _rpc_result(req_id, {
            "content": [{"type": "text", "text": result_text}],
            "isError": False,
        })

    if method == "notifications/initialized":
        return {}  # 通知无需响应

    return _rpc_error(req_id, -32601, f"未知方法：{method}")


def main() -> None:
    """stdio 主循环：逐行读 JSON-RPC 请求，写回响应（MCP stdio transport）。"""
    # 无缓冲 stdin 逐行读；每条请求独立成行（JSON-RPC 消息以换行分隔）。
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue
        resp = handle_request(req)
        if resp:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
