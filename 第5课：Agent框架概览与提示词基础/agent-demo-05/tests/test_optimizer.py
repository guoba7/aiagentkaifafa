from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from meta_agent.prompt_optimizer import auto_score, build_optimizer, optimize
from meta_agent.prompt_optimizer.judge import judge_score, parse_score


def test_auto_score_exact():
    assert auto_score("abc", "abc", metric="exact") == 1.0
    assert auto_score("abc", "def", metric="exact") == 0.0


def test_auto_score_overlap():
    assert auto_score("hello world", "hello world", metric="overlap") == 1.0
    assert auto_score("hello", "hello world", metric="overlap") == 0.5


def test_parse_score():
    assert parse_score("0.85") == 0.85
    assert parse_score("分数是 9") == 1.0  # 越界钳制到 1.0
    assert parse_score("没有数字") == 0.0


def test_judge_score_averages(optimizer_mock):
    s = judge_score("任务", "输入", "输出", "期望", optimizer_mock, passes=2)
    assert s == 0.8


def test_optimize_runs_loop(optimizer_mock):
    r = optimize(
        optimizer_mock,
        "基础提示",
        "任务",
        [{"input": "in", "expected": "out"}],
        max_iter=2,
        threshold=0.0,
        n_candidates=2,
    )
    assert "best_prompt" in r
    assert "best_score" in r
    assert len(r["history"]) == 2
    # 每轮评了 2 个候选
    assert len(r["history"][0]["results"]) == 2


def test_human_in_the_loop_interrupt(optimizer_mock):
    g = build_optimizer(optimizer_mock, checkpointer=MemorySaver())
    cfg = {"configurable": {"thread_id": "human-demo"}}
    inputs = {
        "base_prompt": "基础",
        "task": "任务",
        "eval_set": [{"input": "in", "expected": "out"}],
        "max_iter": 1,
        "threshold": 0.0,
        "n_candidates": 2,
        "enable_human": True,
    }
    first = g.invoke(inputs, cfg)
    assert "__interrupt__" in first  # 已暂停等待人工评分
    resumed = g.invoke(Command(resume=4), cfg)
    assert resumed["human_score"] == 0.8  # 4/5 归一化
