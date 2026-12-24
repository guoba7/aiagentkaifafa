"""运行记录与 token 统计：把一次 run 的过程与结果结构化成可审计、可回滚的 artifact。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from .context import Context
from .types import Message, ToolCall, ToolResult


@dataclass
class TokenUsage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0

    def __add__(self, other: "TokenUsage") -> "TokenUsage":
        return TokenUsage(
            prompt_tokens=self.prompt_tokens + other.prompt_tokens,
            completion_tokens=self.completion_tokens + other.completion_tokens,
            total_tokens=self.total_tokens + other.total_tokens,
        )


@dataclass
class StepRecord:
    """一步的完整记录：LLM 输出、本次 token、工具调用与结果、耗时。"""

    step: int
    usage: TokenUsage
    content: str | None
    tool_calls: list[ToolCall]
    tool_results: list[ToolResult]
    wall_time_ms: int


@dataclass
class RunRecord:
    """一次完整 run 的结构化记录，支持 to_dict 导出、按 step 回滚与撤销。

    注意：undo_actions / checkpoints 里的 undo 闭包与消息快照属于进程内控制结构，
    不参与 to_dict 序列化（审计日志只保留可读信息）。
    """

    task: str
    stop_reason: str
    content: str
    steps: int
    wall_time_ms: int
    detail: str = ""
    usage: TokenUsage = field(default_factory=TokenUsage)
    step_records: list[StepRecord] = field(default_factory=list)
    # checkpoints[i] = 第 i+1 步执行前的消息快照（checkpoints[0] 为初始）
    checkpoints: list[list[Message]] = field(default_factory=list)
    undo_actions: list[tuple[int, Callable[[], None]]] = field(default_factory=list)  # (step, 逆操作)

    def to_dict(self) -> dict[str, Any]:
        return {
            "task": self.task,
            "stop_reason": self.stop_reason,
            "content": self.content,
            "steps": self.steps,
            "wall_time_ms": self.wall_time_ms,
            "detail": self.detail,
            "usage": {
                "prompt_tokens": self.usage.prompt_tokens,
                "completion_tokens": self.usage.completion_tokens,
                "total_tokens": self.usage.total_tokens,
            },
            "step_records": [
                {
                    "step": r.step,
                    "content": r.content,
                    "tool_calls": [tc.name for tc in r.tool_calls],
                    "tool_results": [
                        {
                            "name": t.name,
                            "ok": t.ok,
                            "output": (t.output or "")[:200],
                            "error": t.error,
                        }
                        for t in r.tool_results
                    ],
                    "usage": {
                        "prompt_tokens": r.usage.prompt_tokens,
                        "completion_tokens": r.usage.completion_tokens,
                        "total_tokens": r.usage.total_tokens,
                    },
                    "wall_time_ms": r.wall_time_ms,
                }
                for r in self.step_records
            ],
        }

    def snapshot_at(self, step: int) -> list[Message] | None:
        """返回第 step 步执行前的上下文快照（step=1 为初始状态）。"""
        idx = step - 1
        if 0 <= idx < len(self.checkpoints):
            return self.checkpoints[idx]
        return None

    def rollback_to(self, step: int) -> Context | None:
        """回滚到第 step 步执行之前：逆序撤销 step..end 的工具副作用，返回上下文。

        幂等：已撤销的逆操作会从 undo_actions 中移除，重复调用不会二次撤销。
        """
        snapshot = self.snapshot_at(step)
        if snapshot is None:
            return None
        to_undo = [a for a in self.undo_actions if a[0] >= step]
        for _s, undo in reversed(to_undo):  # 后发生的先撤销
            undo()
        self.undo_actions = [a for a in self.undo_actions if a[0] < step]
        return Context.from_messages(snapshot)

    def undo(self, n: int = 1) -> Context | None:
        """撤销最近 n 步（含工具副作用），返回撤销后的上下文。"""
        if self.steps <= 0:
            return None
        target = max(1, self.steps - n + 1)
        return self.rollback_to(target)
