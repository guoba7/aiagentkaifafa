from agent import Agent, Budget, Hooks, ToolRegistry
from agent.mock import MockLLM
from agent.tools import ReadFileTool
from agent.types import StopReason


def _registry():
    reg = ToolRegistry()
    reg.register(ReadFileTool())
    return reg


def test_completes_when_model_returns_text():
    llm = MockLLM([MockLLM.final("你好")])
    agent = Agent(llm, _registry(), "你是助手", Budget(max_steps=5))
    result = agent.run("打个招呼")
    assert result.stop_reason == StopReason.DONE
    assert result.content == "你好"
    assert result.steps == 1


def test_uses_tool_then_finishes(tmp_path):
    f = tmp_path / "hello.txt"
    f.write_text("hello world")

    llm = MockLLM(
        [
            MockLLM.tool_call("c1", "read_file", {"path": str(f)}),
            MockLLM.final("已读取"),
        ]
    )
    seen = []
    agent = Agent(
        llm, _registry(), "s", Budget(max_steps=5),
        hooks=Hooks(on_tool=lambda tr: seen.append(tr)),
    )
    result = agent.run("读文件")
    assert result.stop_reason == StopReason.DONE
    assert result.steps == 2
    assert seen[0].ok
    assert "hello world" in seen[0].output


def test_tool_error_is_captured(tmp_path):
    llm = MockLLM(
        [
            MockLLM.tool_call("c1", "read_file", {"path": str(tmp_path / "nope.txt")}),
            MockLLM.final("done"),
        ]
    )
    seen = []
    agent = Agent(
        llm, _registry(), "s", Budget(max_steps=5),
        hooks=Hooks(on_tool=lambda tr: seen.append(tr)),
    )
    agent.run("读不存在的文件")
    assert not seen[0].ok
    assert "FileNotFoundError" in seen[0].error


def test_stops_at_max_steps():
    # 模型永远返回工具调用 -> 循环直到 max_steps 才收敛
    llm = MockLLM(
        [MockLLM.tool_call(f"c{i}", "read_file", {"path": "README.md"}) for i in range(100)]
    )
    agent = Agent(llm, _registry(), "s", Budget(max_steps=3))
    result = agent.run("无限循环")
    assert result.stop_reason == StopReason.MAX_STEPS
    assert result.steps == 3


def test_deadline_exceeded():
    llm = MockLLM([MockLLM.final("x")])
    agent = Agent(llm, _registry(), "s", Budget(max_steps=5, deadline=0.0))
    result = agent.run("hi")
    assert result.stop_reason == StopReason.DEADLINE
