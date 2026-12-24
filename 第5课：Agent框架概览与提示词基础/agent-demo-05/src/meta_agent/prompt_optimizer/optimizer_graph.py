"""提示词优化循环子图。

演示 LangGraph：循环（cycle）+ Send 扇出 + interrupt 人在环。
三重保险：max_iter 硬上限 + 收敛阈值 + 候选/评测集规模可配置。
"""
from __future__ import annotations

import operator
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import Send

from ..llm.base import BaseLLMProvider
from .evaluator import auto_score, run_prompt
from .human_loop import request_human_rating
from .judge import judge_score
from .mutator import mutate_prompts


class OptimizerState(TypedDict, total=False):
    # 输入
    base_prompt: str
    task: str
    eval_set: list[dict]
    # 循环控制
    max_iter: int
    threshold: float
    n_candidates: int
    weight_auto: float
    weight_judge: float
    judge_passes: int
    enable_human: bool
    # 每轮
    iteration: int
    candidates: list[str]
    candidate: str  # Send 扇出时注入的单候选
    # 结果（reducer 累加，按 iteration 区分轮次）
    score_results: Annotated[list[dict], operator.add]
    best_prompt: str
    best_score: float
    history: Annotated[list[dict], operator.add]
    done: bool
    human_score: float


def build_optimizer(
    provider: BaseLLMProvider,
    judge_provider: BaseLLMProvider | None = None,
    checkpointer=None,
):
    judge_provider = judge_provider or provider

    def _mutate(state: OptimizerState) -> dict:
        iteration = state.get("iteration", 0) + 1
        base = (
            state["base_prompt"]
            if iteration == 1
            else state.get("best_prompt", state["base_prompt"])
        )
        candidates = mutate_prompts(
            base, state["task"], provider, n=state.get("n_candidates", 3)
        )
        return {"iteration": iteration, "candidates": candidates}

    def _fan_out(state: OptimizerState) -> list[Send]:
        it = state["iteration"]
        # Send 的第二个参数是该分支的完整 state，需把评分上下文一并带上
        common = {
            "iteration": it,
            "task": state["task"],
            "eval_set": state["eval_set"],
            "weight_auto": state.get("weight_auto", 0.5),
            "weight_judge": state.get("weight_judge", 0.5),
            "judge_passes": state.get("judge_passes", 1),
        }
        return [Send("score", {"candidate": c, **common}) for c in state["candidates"]]

    def _score(state: OptimizerState) -> dict:
        candidate = state["candidate"]
        it = state["iteration"]
        auto_scores: list[float] = []
        judge_scores: list[float] = []
        for ex in state["eval_set"]:
            output = run_prompt(candidate, ex["input"], provider)
            auto_scores.append(auto_score(output, ex["expected"]))
            judge_scores.append(
                judge_score(
                    state["task"],
                    ex["input"],
                    output,
                    ex["expected"],
                    judge_provider,
                    passes=state.get("judge_passes", 1),
                )
            )
        a = sum(auto_scores) / len(auto_scores)
        j = sum(judge_scores) / len(judge_scores)
        combined = state.get("weight_auto", 0.5) * a + state.get("weight_judge", 0.5) * j
        return {
            "score_results": [
                {"iteration": it, "prompt": candidate, "auto": a, "judge": j, "combined": combined}
            ]
        }

    def _aggregate(state: OptimizerState) -> dict:
        it = state["iteration"]
        results = [r for r in state.get("score_results", []) if r["iteration"] == it]
        best = max(results, key=lambda r: r["combined"])
        prev = state.get("best_score", -1.0)
        converged = (best["combined"] - prev) < state.get("threshold", 0.05)
        done = converged or it >= state.get("max_iter", 5)
        return {
            "best_prompt": best["prompt"],
            "best_score": best["combined"],
            "history": [
                {
                    "iteration": it,
                    "best_prompt": best["prompt"],
                    "best_score": best["combined"],
                    "results": results,
                }
            ],
            "done": done,
        }

    def _route(state: OptimizerState) -> str:
        if not state["done"]:
            return "mutate"
        if state.get("enable_human"):
            return "human"
        return "end"

    def _human(state: OptimizerState) -> dict:
        score = request_human_rating(state["best_prompt"])
        return {"human_score": score}

    builder = StateGraph(OptimizerState)
    builder.add_node("mutate", _mutate)
    builder.add_node("score", _score)
    builder.add_node("aggregate", _aggregate)
    builder.add_node("human_review", _human)

    builder.add_edge(START, "mutate")
    builder.add_conditional_edges("mutate", _fan_out, ["score"])
    builder.add_edge("score", "aggregate")
    builder.add_conditional_edges(
        "aggregate",
        _route,
        {"mutate": "mutate", "human": "human_review", "end": END},
    )
    builder.add_edge("human_review", END)

    return builder.compile(checkpointer=checkpointer)


def optimize(
    provider: BaseLLMProvider,
    base_prompt: str,
    task: str,
    eval_set: list[dict],
    **kwargs,
) -> dict:
    """便捷入口：同步跑完整优化，返回最优提示词与历史。"""
    graph = build_optimizer(provider)
    inputs = {
        "base_prompt": base_prompt,
        "task": task,
        "eval_set": eval_set,
        "max_iter": kwargs.get("max_iter", 5),
        "threshold": kwargs.get("threshold", 0.05),
        "n_candidates": kwargs.get("n_candidates", 3),
        "weight_auto": kwargs.get("weight_auto", 0.5),
        "weight_judge": kwargs.get("weight_judge", 0.5),
        "judge_passes": kwargs.get("judge_passes", 1),
        "enable_human": kwargs.get("enable_human", False),
    }
    result = graph.invoke(inputs)
    return {
        "best_prompt": result["best_prompt"],
        "best_score": result["best_score"],
        "history": result.get("history", []),
    }
