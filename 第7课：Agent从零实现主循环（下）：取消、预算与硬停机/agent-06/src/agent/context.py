from __future__ import annotations

from typing import Callable

from .types import Message, ToolCall, ToolResult


def naive_token_count(text: str) -> int:
    """近似 token 计数：英文按 ~4 字符/token，中文按 ~1 字/token。仅用于预算，非精确。"""
    if not text:
        return 0
    cjk = sum(1 for ch in text if "一" <= ch <= "鿿")
    other = len(text) - cjk
    return cjk + max(1, other // 4)


def estimate_prompt_tokens(messages: list[Message]) -> int:
    """估算一段消息列表的 prompt token（正文 + 工具调用名/参数）。"""
    total = 0
    for m in messages:
        total += naive_token_count(m.content or "")
        for tc in m.tool_calls or []:
            total += naive_token_count(tc.name) + naive_token_count(str(tc.arguments))
    return total


def estimate_completion_tokens(content: str | None, tool_calls: list[ToolCall] | None) -> int:
    """估算一次模型输出的 completion token（正文 + 工具调用名/参数）。"""
    total = naive_token_count(content or "")
    for tc in tool_calls or []:
        total += naive_token_count(tc.name) + naive_token_count(str(tc.arguments))
    return total


def naive_summarizer(messages: list[Message]) -> str:
    """默认压缩器：把旧消息折叠成要点。真实实现可换成调用 LLM 总结。"""
    lines: list[str] = []
    for m in messages:
        if m.role == "tool":
            lines.append(f"- 工具结果({m.name}): {(m.content or '')[:200]}")
        elif m.tool_calls:
            lines.append(f"- assistant 调用工具: {[tc.name for tc in m.tool_calls]}")
        else:
            lines.append(f"- {m.role}: {(m.content or '')[:200]}")
    return "\n".join(lines)


class Context:
    """消息历史 + token 预算 + 压缩 + 检查点。与墙钟正交的另一条预算线。"""

    def __init__(
        self,
        system_prompt: str | None = None,
        max_tokens: int = 8000,
        token_counter: Callable[[str], int] = naive_token_count,
    ):
        self.messages: list[Message] = []
        self.max_tokens = max_tokens
        self.token_counter = token_counter
        if system_prompt:
            self.messages.append(Message(role="system", content=system_prompt))

    @classmethod
    def from_messages(cls, messages: list[Message], max_tokens: int = 8000) -> "Context":
        """由消息快照重建上下文（用于回滚/撤销后重跑）。"""
        ctx = cls(max_tokens=max_tokens)
        ctx.messages = list(messages)
        return ctx

    def add(self, message: Message) -> None:
        self.messages.append(message)

    def add_user(self, text: str) -> None:
        self.add(Message(role="user", content=text))

    def add_assistant(self, content: str | None, tool_calls: list[ToolCall] | None = None) -> None:
        self.add(Message(role="assistant", content=content, tool_calls=tool_calls))

    def add_tool_result(self, result: ToolResult) -> None:
        content = result.output if result.ok else f"ERROR: {result.error}"
        self.add(Message(role="tool", content=content, tool_call_id=result.call_id, name=result.name))

    def token_count(self) -> int:
        return estimate_prompt_tokens(self.messages)

    def over_budget(self) -> bool:
        return self.token_count() > self.max_tokens

    def checkpoint(self) -> list[Message]:
        """返回当前消息历史的快照（Message 本身不可变，浅拷贝即可）。"""
        return list(self.messages)

    def restore(self, snapshot: list[Message]) -> None:
        self.messages = list(snapshot)

    def compact(self, summarizer: Callable[[list[Message]], str]) -> None:
        """保留所有 system 消息 + 最近 keep 条非 system 消息，其余折叠成一条摘要注记。"""
        keep = 6
        system = [m for m in self.messages if m.role == "system"]
        non_system = [m for m in self.messages if m.role != "system"]
        if len(non_system) <= keep:
            return
        summary = summarizer(non_system[:-keep])
        note = Message(role="system", content=f"[早前对话摘要]\n{summary}")
        self.messages = system + [note] + non_system[-keep:]
