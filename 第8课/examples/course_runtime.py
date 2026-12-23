"""第 8 课：Python 3.11 + Pydantic v2，全部使用本地模拟数据。"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError


class SearchOrdersInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    keyword: str = Field(min_length=1, max_length=50, pattern=r"\S",
                         description="商品关键词，1—50 字符，不能全为空白")
    status: Literal["pending", "paid", "cancelled"]
    limit: int = Field(default=10, ge=1, le=20, description="最多返回多少条订单")


class GetOrderInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    order_id: str = Field(pattern=r"^O-\d{3}$")


@dataclass(frozen=True)
class AuthContext:
    """由已验证登录态构造；绝不能由模型输出或表单直接构造。"""
    tenant_id: str
    user_id: str
    permissions: frozenset[str]


DEMO_AUTH = AuthContext("t-a", "u-1", frozenset({"orders:read"}))
ORDERS = [
    {"order_id": "O-101", "tenant_id": "t-a", "user_id": "u-1", "product": "降噪耳机", "status": "paid"},
    {"order_id": "O-102", "tenant_id": "t-a", "user_id": "u-1", "product": "运动耳机", "status": "pending"},
    {"order_id": "O-103", "tenant_id": "t-a", "user_id": "u-2", "product": "游戏耳机", "status": "paid"},
    {"order_id": "O-201", "tenant_id": "t-b", "user_id": "u-9", "product": "监听耳机", "status": "paid"},
]
SCHEMAS = {"search_orders": SearchOrdersInput, "get_order_detail": GetOrderInput}
IDENTITY_KEYS = {"tenant_id", "user_id", "permissions", "auth", "context"}


def failure(code: str, retryable: bool = False, details: list | None = None) -> dict:
    return {"ok": False, "error": {"code": code, "retryable": retryable,
                                   "details": details or []}}


class ToolGateway:
    def __init__(self) -> None:
        # business_calls 是实际进入业务函数的次数，便于验证非法调用未执行。
        self.business_calls = 0

    def dispatch(self, name: str, raw: dict | str, auth: AuthContext) -> dict:
        if name not in SCHEMAS:
            return failure("UNKNOWN_TOOL")
        if isinstance(raw, str):
            try:
                raw = json.loads(raw)
            except (json.JSONDecodeError, RecursionError):
                return failure("INVALID_JSON", True)
        if not isinstance(raw, dict):
            return failure("INVALID_ARGS", True, [{"field": "$", "code": "object_required"}])
        if IDENTITY_KEYS.intersection(raw):
            # 课程的明确策略：模型尝试指定身份，硬停机而不是自动重填。
            return failure("IDENTITY_OVERRIDE")
        try:
            args = SCHEMAS[name].model_validate(raw)
        except ValidationError as exc:
            # 白名单错误字段；不把原始 input、上下文或凭据回传给模型。
            details = [{"field": ".".join(map(str, e["loc"])),
                        "code": e["type"], "message": e["msg"]}
                       for e in exc.errors()]
            return failure("INVALID_ARGS", True, details)
        if "orders:read" not in auth.permissions:
            return failure("PERMISSION_DENIED")

        if name == "search_orders":
            self.business_calls += 1
            # 登录态限定租户和用户，模型只能提供查询条件。
            matched = [o for o in ORDERS
                       if o["tenant_id"] == auth.tenant_id
                       and o["user_id"] == auth.user_id
                       and args.keyword in o["product"] and o["status"] == args.status]
            public = [{k: o[k] for k in ("order_id", "product", "status")}
                      for o in matched[:args.limit]]
            return {"ok": True, "data": public}

        # 对详情查询同样在服务端做资源归属检查。
        owned = next((o for o in ORDERS if o["order_id"] == args.order_id
                      and o["tenant_id"] == auth.tenant_id
                      and o["user_id"] == auth.user_id), None)
        if owned is None:
            # 不向调用者泄露“订单存在但属于另一个租户”。
            return failure("NOT_FOUND_OR_FORBIDDEN")
        self.business_calls += 1
        return {"ok": True, "data": {k: owned[k] for k in ("order_id", "product", "status")}}


def run_scripted_agent(calls: list[dict[str, Any]], auth: AuthContext = DEMO_AUTH,
                       max_refills: int = 1, max_steps: int = 4,
                       wall_seconds: float = 5.0) -> dict:
    """假模型：每一项是下一次模型返回。初次 + 最多 1 次修正，受总预算约束。"""
    if max_refills < 0 or max_steps < 1 or wall_seconds <= 0:
        raise ValueError("预算必须有效")
    gateway, trace = ToolGateway(), []
    deadline, refills = time.monotonic() + wall_seconds, 0
    for step, call in enumerate(calls, 1):
        if step > max_steps or time.monotonic() >= deadline:
            return {"status": "BUDGET_EXHAUSTED", "trace": trace,
                    "business_calls": gateway.business_calls}
        # 此演示始终是一条工具意图的参数重填。第 9 课才引入重规划。
        if step > 1 and call["name"] != calls[0]["name"]:
            return {"status": "TOOL_SWITCH_NOT_ALLOWED", "trace": trace,
                    "business_calls": gateway.business_calls}
        result = gateway.dispatch(call["name"], call["arguments"], auth)
        trace.append({"step": step, "tool": call["name"], "result": result})
        if result["ok"]:
            return {"status": "SUCCESS", "trace": trace,
                    "business_calls": gateway.business_calls}
        if not result["error"]["retryable"]:
            return {"status": "STOPPED", "trace": trace,
                    "business_calls": gateway.business_calls}
        if refills >= max_refills:
            return {"status": "REFILL_LIMIT", "trace": trace,
                    "business_calls": gateway.business_calls}
        refills += 1
    return {"status": "NEEDS_MORE_INPUT", "trace": trace,
            "business_calls": gateway.business_calls}


if __name__ == "__main__":
    calls = [{"name": "search_orders", "arguments": {"keyword": "耳机", "status": "paid", "limit": 1000}},
             {"name": "search_orders", "arguments": {"keyword": "耳机", "status": "paid", "limit": 5}}]
    print(json.dumps(run_scripted_agent(calls), ensure_ascii=False, indent=2))
