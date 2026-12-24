from agent import Agent, Budget, ToolRegistry
from agent.mock import MockLLM
from agent.tools import ReadFileTool, WriteFileTool
from agent.types import StopReason


def _read_registry():
    reg = ToolRegistry()
    reg.register(ReadFileTool())
    return reg


def _write_registry():
    reg = ToolRegistry()
    reg.register(WriteFileTool())
    return reg


# ---------- token 消耗 ----------

def test_usage_tracked():
    llm = MockLLM([MockLLM.final("你好，世界")])
    agent = Agent(llm, _read_registry(), "s", Budget(max_steps=5))
    result = agent.run("hi")
    assert result.usage.total_tokens > 0
    assert result.usage.prompt_tokens > 0
    assert result.usage.completion_tokens > 0


def test_usage_accumulates_across_steps():
    llm = MockLLM([
        MockLLM.tool_call("c1", "read_file", {"path": "README.md"}),
        MockLLM.final("总结"),
    ])
    agent = Agent(llm, _read_registry(), "s", Budget(max_steps=5))
    result = agent.run("读文件")
    # 两步都有 completion 消耗，累计应大于单步
    assert result.usage.completion_tokens >= result.step_records[0].usage.completion_tokens
    assert len(result.step_records) == 2


# ---------- 任务记录日志 ----------

def test_step_records_populated():
    llm = MockLLM([
        MockLLM.tool_call("c1", "read_file", {"path": "README.md"}),
        MockLLM.final("总结"),
    ])
    agent = Agent(llm, _read_registry(), "s", Budget(max_steps=5))
    result = agent.run("读文件")
    assert len(result.step_records) == 2
    assert result.step_records[0].tool_calls[0].name == "read_file"
    assert result.step_records[0].tool_results[0].ok


def test_to_dict_serializable():
    llm = MockLLM([MockLLM.final("hi")])
    agent = Agent(llm, _read_registry(), "s", Budget(max_steps=5))
    result = agent.run("hi")
    d = result.to_dict()
    assert d["stop_reason"] == StopReason.DONE
    assert "usage" in d and "step_records" in d
    assert d["usage"]["total_tokens"] > 0
    assert isinstance(d["step_records"], list)


# ---------- 可逆工具 / 撤销 ----------

def test_write_file_undo_direct(tmp_path):
    f = tmp_path / "a.txt"
    f.write_text("orig")
    tool = WriteFileTool()
    outcome = tool.run(str(f), "new")
    assert f.read_text() == "new"
    outcome.undo()
    assert f.read_text() == "orig"


def test_rollback_restores_file_and_context(tmp_path):
    f = tmp_path / "a.txt"
    f.write_text("orig")
    llm = MockLLM([
        MockLLM.tool_call("c1", "write_file", {"path": str(f), "content": "changed"}),
        MockLLM.final("done"),
    ])
    agent = Agent(llm, _write_registry(), "s", Budget(max_steps=5))
    result = agent.run("写文件")
    assert f.read_text() == "changed"

    ctx = result.rollback_to(1)  # 回滚到第 1 步之前：撤销 write_file 副作用
    assert ctx is not None
    assert f.read_text() == "orig"
    assert "tool" not in [m.role for m in ctx.messages]


def test_undo_last_steps_restores(tmp_path):
    f = tmp_path / "a.txt"
    f.write_text("orig")
    llm = MockLLM([
        MockLLM.tool_call("c1", "write_file", {"path": str(f), "content": "changed"}),
        MockLLM.final("done"),
    ])
    agent = Agent(llm, _write_registry(), "s", Budget(max_steps=5))
    result = agent.run("写文件")
    ctx = result.undo(2)  # 撤销最近 2 步（含 write_file）
    assert ctx is not None
    assert f.read_text() == "orig"


def test_run_from_rollback(tmp_path):
    f = tmp_path / "a.txt"
    f.write_text("orig")
    llm = MockLLM([
        MockLLM.tool_call("c1", "write_file", {"path": str(f), "content": "changed"}),
        MockLLM.final("done"),
    ])
    agent = Agent(llm, _write_registry(), "s", Budget(max_steps=5))
    r1 = agent.run("写文件")
    ctx = r1.rollback_to(1)
    assert f.read_text() == "orig"

    r2 = agent.run_from(ctx, "换个写法")  # 从回滚后的上下文续跑
    assert r2.stop_reason == StopReason.DONE
