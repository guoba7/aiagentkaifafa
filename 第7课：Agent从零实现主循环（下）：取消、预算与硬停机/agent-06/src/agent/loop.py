"""主循环：agent 的核心闭环状态机。

每轮迭代的四步（对应一个 ReAct 循环）：
  1. LLM      —— 调用模型，携带绝对 deadline、per-call timeout 与取消 token
  2. DECIDE   —— 无 tool_calls → 产出最终回答，闭环收敛（DONE）
  3. EXECUTE  —— 逐个执行工具，结果带 elapsed_ms 回填 context
  4. OBSERVE  —— 上下文超 token 预算则触发压缩

循环的每条退出路径都返回显式的、具体的 stop_reason（见 types.StopReason），
保证闭环一定能收敛，不会死循环。取消/停机分两档：cancel()（软）与 hard_stop()（硬）。
run() 返回 RunRecord：含逐步日志、累计 token、检查点与工具逆操作，支持审计与回滚/撤销。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Protocol

from .cancel import CancelledError, CancellationToken
from .clock import Clock
from .context import Context, naive_summarizer
from .llm import LLMError, LLMResponse, LLMTimeoutError
from .record import RunRecord, StepRecord, TokenUsage
from .registry import ToolRegistry
from .types import Message, StopReason


@dataclass
class Budget:
    """墙钟 + 步数 + token 三条预算线，均可独立触发显式 stop_reason。"""

    max_steps: int = 20
    deadline: float | None = 120.0  # 总墙钟秒数，None 表示不限
    llm_timeout: float = 60.0  # 单次 LLM 调用总超时
    tool_timeout: float = 30.0  # 单工具执行超时
    max_context_tokens: int = 8000  # 上下文窗口预算（触发压缩）
    max_total_tokens: int | None = None  # 全程累计输出 token 预算，None 表示不限
    time_pressure_threshold: float = 15.0  # 剩余时间低于此值触发收尾提示


class LLM(Protocol):
    def chat(
        self,
        messages,
        tools,
        deadline: float | None = None,
        timeout: float | None = None,
        token: CancellationToken | None = None,
    ) -> LLMResponse:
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
        token: CancellationToken | None = None,
    ):
        self.llm = llm
        self.tools = tools
        self.system_prompt = system_prompt
        self.budget = budget or Budget()
        self.hooks = hooks or Hooks()
        self._token = token or CancellationToken()
        self._pressure_injected = False
        self._usage = TokenUsage()
        self._checkpoints: list[list[Message]] = []
        self._undo_actions: list[tuple[int, Callable[[], None]]] = []

    def cancel(self) -> None:
        """软停机：尽快收尾，在下一个检查点中断。"""
        self._token.cancel(hard=False)

    def hard_stop(self) -> None:
        """硬停机：立即中断在途 LLM 调用与子进程工具。"""
        self._token.cancel(hard=True)
        abort = getattr(self.llm, "abort", None)
        if callable(abort):
            abort()

    def run(self, task: str) -> RunRecord:
        context = Context(self.system_prompt, self.budget.max_context_tokens)
        context.add_user(task)
        return self._run_loop(context, task)

    def run_from(self, context: Context, task: str) -> RunRecord:
        """从回滚/撤销得到的上下文继续运行（不再重复注入 system prompt）。"""
        context.add_user(task)
        return self._run_loop(context, task)

    def _run_loop(self, context: Context, task: str) -> RunRecord:
        clock = Clock(self.budget.deadline)
        self._usage = TokenUsage()
        self._checkpoints = [context.checkpoint()]  # checkpoints[0] = 初始
        self._undo_actions = []
        self._pressure_injected = False
        step_records: list[StepRecord] = []
        steps = 0
        try:
            for step in range(1, self.budget.max_steps + 1):
                self._token.throw_if_cancelled("loop checkpoint")
                if clock.expired():
                    return self._build(task, "", StopReason.DEADLINE, step - 1, clock, step_records)

                self._inject_time_pressure(context, clock)
                if self.hooks.on_step:
                    self.hooks.on_step(step)

                # 1. LLM（携带 deadline / per-call timeout / 取消 token）
                try:
                    response = self.llm.chat(
                        context.messages,
                        self.tools.definitions(),
                        deadline=clock.deadline,
                        timeout=self.budget.llm_timeout,
                        token=self._token,
                    )
                except LLMTimeoutError as exc:
                    return self._build(task, "", StopReason.LLM_TIMEOUT, step, clock, step_records, detail=str(exc))
                except LLMError as exc:
                    if clock.expired():
                        return self._build(task, "", StopReason.DEADLINE, step, clock, step_records, detail=str(exc))
                    return self._build(task, "", StopReason.LLM_ERROR, step, clock, step_records, detail=str(exc))
                steps = step  # LLM 已完成决策，计为一次迭代
                step_usage = response.usage or TokenUsage()
                self._usage = self._usage + step_usage
                if self.hooks.on_llm:
                    self.hooks.on_llm(response)

                # 记账：累计输出 token 超预算则停机
                if self._over_total_budget():
                    step_records.append(StepRecord(step, step_usage, response.content, list(response.tool_calls), [], clock.elapsed_ms()))
                    return self._build(
                        task, "", StopReason.TOKEN_BUDGET, step, clock, step_records,
                        detail=f"累计输出 {self._usage.completion_tokens} tokens > {self.budget.max_total_tokens}",
                    )

                # 2. DECIDE：无工具调用 → 最终回答，闭环收敛
                if not response.has_tool_calls:
                    step_records.append(StepRecord(step, step_usage, response.content, [], [], clock.elapsed_ms()))
                    return self._build(task, response.content or "", StopReason.DONE, step, clock, step_records)

                # 3. EXECUTE：逐个执行工具，结果回填
                context.add_assistant(response.content, response.tool_calls)
                tool_results = []
                for call in response.tool_calls:
                    self._token.throw_if_cancelled("tool loop")
                    if clock.expired():
                        return self._build(task, "", StopReason.DEADLINE, step, clock, step_records)
                    result = self.tools.execute(call, self.budget.tool_timeout, self._token)
                    context.add_tool_result(result)
                    tool_results.append(result)
                    if result.undo is not None:
                        self._undo_actions.append((step, result.undo))
                    if self.hooks.on_tool:
                        self.hooks.on_tool(result)

                step_records.append(StepRecord(step, step_usage, response.content, list(response.tool_calls), tool_results, clock.elapsed_ms()))

                # 4. OBSERVE：上下文超预算则压缩
                if context.over_budget():
                    context.compact(naive_summarizer)

                # 下一步前的检查点
                self._checkpoints.append(context.checkpoint())

            return self._build(task, "", StopReason.MAX_STEPS, self.budget.max_steps, clock, step_records)
        except CancelledError as exc:
            reason = StopReason.HARD_STOP if exc.hard else StopReason.CANCELLED
            return self._build(task, "", reason, steps, clock, step_records, detail=exc.detail)

    def _over_total_budget(self) -> bool:
        return (
            self.budget.max_total_tokens is not None
            and self._usage.completion_tokens > self.budget.max_total_tokens
        )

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

    def _build(
        self,
        task: str,
        content: str,
        reason: str,
        steps: int,
        clock: Clock,
        step_records: list[StepRecord],
        detail: str = "",
    ) -> RunRecord:
        return RunRecord(
            task=task,
            stop_reason=reason,
            content=content,
            steps=steps,
            wall_time_ms=clock.elapsed_ms(),
            detail=detail,
            usage=self._usage,
            step_records=step_records,
            checkpoints=self._checkpoints,
            undo_actions=self._undo_actions,
        )
