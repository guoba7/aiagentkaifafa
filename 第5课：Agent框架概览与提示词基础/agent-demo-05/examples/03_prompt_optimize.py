"""例 3：提示词优化循环。

演示 LangGraph：循环（cycle）+ Send 扇出 + 组合反馈（评测集 + Judge）。

运行：.venv/bin/python examples/03_prompt_optimize.py
这里用上下文感知的 mock provider 演示循环机制；换成真实模型（ollama 等）
即可看到真实的分数提升与收敛。
"""
from __future__ import annotations

from typing import Iterator

from langchain_core.messages import BaseMessage, SystemMessage

from meta_agent.llm.base import BaseLLMProvider
from meta_agent.prompt_optimizer import optimize


class _OptimizerMockProvider(BaseLLMProvider):
    """按 system 提示词内容返回不同结果，驱动优化循环。"""

    def generate(self, messages: list[BaseMessage], **kwargs) -> str:
        system = ""
        for m in messages:
            if isinstance(m, SystemMessage):
                system = m.content
        if "优化专家" in system:  # mutator
            return (
                '["请把输入翻译成英文，保留技术术语。", '
                '"你是翻译专家，将中文技术文档准确译为英文，保持术语一致。"]'
            )
        if "评测员" in system:  # judge
            return "0.85"
        # run_prompt：回显输入
        return f"译:{messages[-1].content}"

    def stream(self, messages: list[BaseMessage], **kwargs) -> Iterator[str]:
        yield self.generate(messages, **kwargs)


def main() -> None:
    provider = _OptimizerMockProvider()

    base_prompt = "把中文翻译成英文"
    task = "技术文档中译英"
    eval_set = [{"input": "数据库索引", "expected": "Database index"}]

    result = optimize(
        provider,
        base_prompt=base_prompt,
        task=task,
        eval_set=eval_set,
        max_iter=2,          # 演示：固定跑 2 轮
        threshold=0.0,       # 演示：不因分数提升而提前收敛
        n_candidates=2,
    )

    print("最优提示词:", result["best_prompt"])
    print("最优分数:", round(result["best_score"], 3))
    print("\n迭代历史：")
    for h in result["history"]:
        print(f"  第 {h['iteration']} 轮  best={round(h['best_score'], 3)}  "
              f"候选数={len(h['results'])}")
        for r in h["results"]:
            print(f"      auto={round(r['auto'], 3)} judge={round(r['judge'], 3)} "
                  f"combined={round(r['combined'], 3)}")


if __name__ == "__main__":
    main()
