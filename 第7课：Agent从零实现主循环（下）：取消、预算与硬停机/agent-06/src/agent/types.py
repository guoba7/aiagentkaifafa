from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Callable


class StopReason:
    """主循环的终止原因——闭环必须能收敛到其中之一，越具体越利于观测。"""

    # 正常收敛
    DONE = "done"
    # 资源预算耗尽
    MAX_STEPS = "max_steps"
    DEADLINE = "deadline"
    LLM_TIMEOUT = "llm_timeout"
    TOKEN_BUDGET = "token_budget"
    CONTEXT_OVERFLOW = "context_overflow"
    # 错误
    LLM_ERROR = "llm_error"
    TOOL_ERROR = "tool_error"
    # 取消 / 停机
    CANCELLED = "cancelled"
    HARD_STOP = "hard_stop"


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any] = field(default_factory=dict)

    def to_wire(self) -> dict[str, Any]:
        # OpenAI 协议里 arguments 是 JSON 字符串，不是对象
        return {
            "id": self.id,
            "type": "function",
            "function": {
                "name": self.name,
                "arguments": json.dumps(self.arguments, ensure_ascii=False),
            },
        }


@dataclass
class Message:
    role: str  # system | user | assistant | tool
    content: str | None = None
    tool_calls: list[ToolCall] | None = None
    tool_call_id: str | None = None
    name: str | None = None  # 仅 tool 消息使用（工具名）

    def to_wire(self) -> dict[str, Any]:
        msg: dict[str, Any] = {"role": self.role}
        if self.role == "tool":
            msg["tool_call_id"] = self.tool_call_id
            msg["content"] = self.content or ""
            if self.name:
                msg["name"] = self.name
        else:
            msg["content"] = self.content
            if self.tool_calls:
                msg["tool_calls"] = [tc.to_wire() for tc in self.tool_calls]
        return msg


@dataclass
class ToolResult:
    call_id: str
    name: str
    output: str = ""
    error: str | None = None
    elapsed_ms: int = 0  # 墙钟计时：该工具执行耗时
    undo: Callable[[], None] | None = None  # 可逆工具的逆操作，撤销本次副作用

    @property
    def ok(self) -> bool:
        return self.error is None


@dataclass
class ToolOutcome:
    """可逆工具的返回值：既可以是普通 str，也可以是本结构（携带可选逆操作）。"""

    output: str
    undo: Callable[[], None] | None = None
