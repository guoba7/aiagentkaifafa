"""业务工具（写操作）定义：工具 schema 与「执行」两分离。

设计原理（为什么这样组织）：
1. 工具 = 名字 + 描述 + 参数 schema（供 LLM function-calling 决策）+ 是否写操作。
   写操作（下单 / 改数据 / 约时间）必须经人确认，读操作不需要。
2. 定义与执行分离：TOOLS 是纯数据（无副作用），execute_tool() 才真正落库。
   这样 plan 节点用 TOOLS 让 LLM 判断「用户想不想写」，confirm 通过后才调 execute，
   保证「没确认就绝不产生写副作用」——这正是第 3 课 human-in-the-loop 的核心。
3. schema 用 OpenAI function-calling 的 JSON Schema 格式，ChatOpenAI(DeepSeek) 与
   mock 模型都能直接 bind，无需额外转换（第 8 课 MCP 也复用同一份 schema）。
"""
import json
from typing import Any

# ---- 写工具清单 ----
# is_write=True 的工具在图中会走「plan → confirm(interrupt) → execute」，
# 未确认前不落库。这里的三个工具覆盖了业务助手的典型写动作。
TOOLS: list[dict[str, Any]] = [
    {
        "name": "place_order",
        "description": "创建一个订单。属于写操作，执行前必须征得用户确认。",
        "is_write": True,
        "parameters": {
            "type": "object",
            "properties": {
                "product": {"type": "string", "description": "商品或服务名称"},
                "quantity": {"type": "integer", "description": "数量"},
                "customer": {"type": "string", "description": "客户名称"},
            },
            "required": ["product", "quantity", "customer"],
        },
    },
    {
        "name": "update_customer",
        "description": "修改客户资料（如联系方式、地址）。属于写操作，执行前必须征得用户确认。",
        "is_write": True,
        "parameters": {
            "type": "object",
            "properties": {
                "customer": {"type": "string", "description": "客户名称"},
                "field": {"type": "string", "description": "要修改的字段，如 phone/email/address"},
                "value": {"type": "string", "description": "修改后的新值"},
            },
            "required": ["customer", "field", "value"],
        },
    },
    {
        "name": "schedule_appointment",
        "description": "为客户预约一个时间（如上门/会议）。属于写操作，执行前必须征得用户确认。",
        "is_write": True,
        "parameters": {
            "type": "object",
            "properties": {
                "customer": {"type": "string", "description": "客户名称"},
                "when": {"type": "string", "description": "预约时间，如 2026-10-01 14:00"},
                "purpose": {"type": "string", "description": "预约目的"},
            },
            "required": ["customer", "when"],
        },
    },
]

# 写工具名称集合：plan 节点据此判断是否触发确认回环。
WRITE_TOOL_NAMES = {t["name"] for t in TOOLS if t["is_write"]}

# 「无需写操作」占位工具：plan 节点用 tool_choice="required" 强制模型必选一个工具，
# 读问题就选 respond、写问题就选具体写工具。这样意图识别是确定性的，而非依赖模型
# 自由发挥（否则 DeepSeek 面对写诉求可能反问而非产出 tool_call）。
RESPOND_TOOL = {
    "name": "respond",
    "description": "用户的问题只是咨询/问答，不需要执行任何写操作（下单/改数据/约时间）。选择本工具表示直接进入回答。",
    "is_write": False,
    "parameters": {"type": "object", "properties": {}, "required": []},
}


def _to_spec(t: dict[str, Any]) -> dict[str, Any]:
    """把内部工具定义转成 OpenAI function 规格。"""
    return {
        "type": "function",
        "function": {
            "name": t["name"],
            "description": t["description"],
            "parameters": t["parameters"],
        },
    }


def tool_specs() -> list[dict[str, Any]]:
    """返回所有写工具的 OpenAI function 规格（不含 respond）。"""
    return [_to_spec(t) for t in TOOLS]


def plan_tool_specs(domain_tools: list[str]) -> list[dict[str, Any]]:
    """plan 节点用的工具规格：领域允许的写工具 + respond 占位工具。

    respond 让「读 vs 写」的意图识别变成确定性二选一（配 tool_choice="required"）。
    """
    specs = [_to_spec(t) for t in TOOLS if t["name"] in domain_tools]
    specs.append(_to_spec(RESPOND_TOOL))
    return specs


def execute_tool(name: str, args: dict[str, Any]) -> str:
    """「执行」写工具：把拟执行的动作落成一条审计记录，返回人类可读的结果。

    原理：真实业务中这里会调用下单系统 / 改 CRM / 写日历；本项目为教学，落库到
    `actions` 表（审计留痕）并返回结果文本，既保证链路真实（有持久化副作用），
    又无需外部系统。落库由 caller（execute 节点）传入 tenant/user 后写入，这里只
    返回结果描述，职责单一。
    """
    summary = json.dumps(args, ensure_ascii=False)
    return f"已执行 {name}：{summary}"
