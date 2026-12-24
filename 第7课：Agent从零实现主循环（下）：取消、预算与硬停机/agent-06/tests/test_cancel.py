import threading
import time

from agent import (
    Agent,
    Budget,
    CancellationToken,
    LLMError,
    LLMTimeoutError,
    ToolRegistry,
)
from agent.cancel import CancelledError
from agent.mock import MockLLM
from agent.tools import ReadFileTool, RunShellTool
from agent.types import StopReason


def _registry():
    reg = ToolRegistry()
    reg.register(ReadFileTool())
    return reg


# ---------- 取消（软停机） ----------

def test_cancel_before_run_returns_cancelled():
    token = CancellationToken()
    token.cancel()
    agent = Agent(MockLLM([MockLLM.final("hi")]), _registry(), "s", Budget(max_steps=5), token=token)
    result = agent.run("hi")
    assert result.stop_reason == StopReason.CANCELLED
    assert result.steps == 0


def test_cancel_mid_loop_returns_cancelled():
    token = CancellationToken()

    class CancelThenToolCall:
        def chat(self, messages, tools, deadline=None, timeout=None, token=None):
            token.cancel()  # 模拟外部线程在第一次 LLM 调用后触发取消
            return MockLLM.tool_call("c1", "read_file", {"path": "README.md"})

    agent = Agent(CancelThenToolCall(), _registry(), "s", Budget(max_steps=5), token=token)
    result = agent.run("hi")
    assert result.stop_reason == StopReason.CANCELLED


def test_llm_raises_cancelled_error():
    class RaiseCancelled:
        def chat(self, messages, tools, deadline=None, timeout=None, token=None):
            raise CancelledError(hard=False, detail="llm streaming")

    agent = Agent(RaiseCancelled(), _registry(), "s", Budget(max_steps=5))
    result = agent.run("hi")
    assert result.stop_reason == StopReason.CANCELLED
    assert result.detail == "llm streaming"


# ---------- 硬停机 ----------

def test_hard_stop_returns_hard_stop():
    token = CancellationToken()
    token.cancel(hard=True)
    agent = Agent(MockLLM([MockLLM.final("hi")]), _registry(), "s", Budget(max_steps=5), token=token)
    result = agent.run("hi")
    assert result.stop_reason == StopReason.HARD_STOP


def test_hard_stop_calls_llm_abort():
    class LLM:
        def __init__(self):
            self.aborted = False

        def chat(self, messages, tools, deadline=None, timeout=None, token=None):
            return MockLLM.final("x")

        def abort(self):
            self.aborted = True

    llm = LLM()
    agent = Agent(llm, _registry(), "s", Budget(max_steps=5))
    agent.hard_stop()
    assert llm.aborted is True


# ---------- 预算 ----------

def test_token_budget_exceeded():
    llm = MockLLM([MockLLM.final("这是一段会超过预算的输出" * 50)])
    agent = Agent(llm, _registry(), "s", Budget(max_steps=5, max_total_tokens=10))
    result = agent.run("hi")
    assert result.stop_reason == StopReason.TOKEN_BUDGET
    assert "tokens" in result.detail


def test_token_budget_not_exceeded_when_unlimited():
    llm = MockLLM([MockLLM.final("这是一段会超过预算的输出" * 50)])
    agent = Agent(llm, _registry(), "s", Budget(max_steps=5))  # max_total_tokens=None
    result = agent.run("hi")
    assert result.stop_reason == StopReason.DONE


def test_llm_timeout_maps_to_llm_timeout():
    class TimeoutLLM:
        def chat(self, messages, tools, deadline=None, timeout=None, token=None):
            raise LLMTimeoutError("LLM call timeout (60s)")

    agent = Agent(TimeoutLLM(), _registry(), "s", Budget(max_steps=5))
    result = agent.run("hi")
    assert result.stop_reason == StopReason.LLM_TIMEOUT
    assert "timeout" in result.detail


def test_llm_error_maps_to_llm_error():
    class ErrorLLM:
        def chat(self, messages, tools, deadline=None, timeout=None, token=None):
            raise LLMError("LLM HTTP error: 500")

    agent = Agent(ErrorLLM(), _registry(), "s", Budget(max_steps=5))
    result = agent.run("hi")
    assert result.stop_reason == StopReason.LLM_ERROR
    assert "500" in result.detail


# ---------- 工具硬停机（子进程 kill） ----------

def test_run_shell_timeout_kills_subprocess():
    tool = RunShellTool(timeout=0.3)
    start = time.monotonic()
    out = tool.run("sleep 30")
    elapsed = time.monotonic() - start
    assert "超时" in out
    assert elapsed < 2.0  # 远小于 sleep 30，证明子进程被真正 kill


def test_run_shell_cancel_kills_subprocess():
    token = CancellationToken()
    tool = RunShellTool(timeout=10.0)
    holder = {}

    def run():
        try:
            tool.run("sleep 30", cancel=token)
        except CancelledError as exc:
            holder["hard"] = exc.hard
            holder["detail"] = exc.detail

    t = threading.Thread(target=run)
    t.start()
    time.sleep(0.2)
    token.cancel(hard=True)
    t.join(timeout=3.0)
    assert not t.is_alive(), "run_shell 未在取消后及时返回"
    assert holder.get("hard") is True
    assert "run_shell" in holder.get("detail", "")
