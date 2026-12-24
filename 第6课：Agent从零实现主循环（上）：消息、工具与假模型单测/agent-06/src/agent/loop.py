"""主循环：agent 的核心闭环状态机。

每轮迭代的四步（对应一个 ReAct 循环）：
  1. LLM      —— 调用模型，携带绝对 deadline（流式期间逐 chunk 检查墙钟）
  2. DECIDE   —— 无 tool_calls → 产出最终回答，闭环收敛（DONE）
  3. EXECUTE  —— 逐个执行工具，结果带 elapsed_ms 回填 context
  4. OBSERVE  —— 上下文超 token 预算则触发压缩

循环的每条退出路径都返回显式的 stop_reason（见 types.StopReason），
保证闭环一定能收敛，不会死循环。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Protocol

from .clock import Clock
from .context import Context, naive_summarizer
from .llm import LLMResponse
from .registry import ToolRegistry
from .types import AgentResult, Message, StopReason


@dataclass
class Budget:
    """墙钟 + 步数 + 上下文三条预算线。"""

    max_steps: int = 20
    deadline: float | None = 120.0  # 总墙钟秒数，None 表示不限
    tool_timeout: float = 30.0  # 单工具执行超时
    max_context_tokens: int = 8000
    time_pressure_threshold: float = 15.0  # 剩余时间低于此值触发收尾提示


class LLM(Protocol):
    def chat(self, messages, tools, deadline=None) -> LLMResponse:
        ...


@dataclass
class Hooks:
    """可选回调，用于观测主循环的每一步（打印/日志/遥测）。"""

    on_step: Callable[[int], None] | None = None
    on_llm: Callable[[LLMResponse], None] | None = None
    on_tool: Callable[[Any], None] | None = None  # ToolResult


class Agent:
    def __init__(
        self,
        llm: LLM,
        tools: ToolRegistry,
        system_prompt: str,
        budget: Budget | None = None,
        hooks: Hooks | None = None,
        abort_check: Callable[[], bool] | None = None,
    ):
        self.llm = llm
        self.tools = tools
        self.system_prompt = system_prompt
        self.budget = budget or Budget()
        self.hooks = hooks or Hooks()
        self.abort_check = abort_check
        self._pressure_injected = False

    def run(self, task: str) -> AgentResult:
        clock = Clock(self.budget.deadline)
        context = Context(self.system_prompt, self.budget.max_context_tokens)
        context.add_user(task)

        for step in range(1, self.budget.max_steps + 1):
            if self.abort_check is not None and self.abort_check():
                return self._result("", StopReason.ABORTED, step - 1, clock)
            if clock.expired():
                return self._result("", StopReason.DEADLINE, step - 1, clock)

            self._inject_time_pressure(context, clock)
            if self.hooks.on_step:
                self.hooks.on_step(step)

            # 1. LLM（携带绝对 deadline，供客户端在流式期间逐 chunk 检查）
            response = self.llm.chat(
                context.messages, self.tools.definitions(), clock.deadline
            )
            if self.hooks.on_llm:
                self.hooks.on_llm(response)

            # 2. DECIDE：无工具调用 → 最终回答，闭环收敛
            if not response.has_tool_calls:
                return self._result(response.content or "", StopReason.DONE, step, clock)

            # 3. EXECUTE：逐个执行工具，结果回填
            context.add_assistant(response.content, response.tool_calls)
            for call in response.tool_calls:
                if self.abort_check is not None and self.abort_check():
                    return self._result("", StopReason.ABORTED, step, clock)
                if clock.expired():
                    return self._result("", StopReason.DEADLINE, step, clock)
                result = self.tools.execute(call, self.budget.tool_timeout)
                context.add_tool_result(result)
                if self.hooks.on_tool:
                    self.hooks.on_tool(result)

            # 4. OBSERVE：上下文超预算则压缩
            if context.over_budget():
                context.compact(naive_summarizer)

        return self._result("", StopReason.MAX_STEPS, self.budget.max_steps, clock)

    def _inject_time_pressure(self, context: Context, clock: Clock) -> None:
        """临近 deadline 时注入一次收尾提示，让模型感知墙钟时间。"""
        if self._pressure_injected:
            return
        remaining = clock.remaining()
        if remaining is not None and remaining <= self.budget.time_pressure_threshold:
            context.add(
                Message(
                    role="system",
                    content=(
                        f"[时间提示] 任务剩余墙钟时间约 {int(remaining)} 秒，"
                        "请尽快收敛并给出最终结论，不要再发起新的工具调用。"
                    ),
                )
            )
            self._pressure_injected = True

    @staticmethod
    def _result(content: str, reason: str, steps: int, clock: Clock) -> AgentResult:
        return AgentResult(
            content=content, stop_reason=reason, steps=steps, wall_time_ms=clock.elapsed_ms()
        )
