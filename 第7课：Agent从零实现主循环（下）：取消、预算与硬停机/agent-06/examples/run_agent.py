"""运行一个完整 agent 示例。

用法（在项目根目录执行）：
  # 离线演示（MockLLM，无需 API key，跑通整个主循环）
  python examples/run_agent.py --mock

  # 真实模型（任意 OpenAI 兼容端点）
  OPENAI_BASE_URL=https://api.openai.com/v1 \
  OPENAI_API_KEY=sk-xxx \
  python examples/run_agent.py --task "读取 README.md 并总结这个项目" --model gpt-4o-mini

  # 不注册 run_shell 工具（更安全）
  python examples/run_agent.py --mock --no-shell
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

# 让示例脚本无需 pip install 也能直接运行（把 src 加入 import 路径）
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from agent import Agent, Budget, Hooks, OpenAICompatClient, ToolRegistry  # noqa: E402
from agent.mock import MockLLM  # noqa: E402
from agent.tools import ReadFileTool, RunShellTool, WriteFileTool  # noqa: E402


def build_tools(include_shell: bool) -> ToolRegistry:
    reg = ToolRegistry()
    reg.register(ReadFileTool())
    reg.register(WriteFileTool())
    if include_shell:
        reg.register(RunShellTool())
    return reg


def build_mock() -> MockLLM:
    """编排 mock 响应：读一个存在的文件 -> 读一个不存在的文件（演示工具错误）-> 最终结论。"""
    return MockLLM(
        [
            MockLLM.tool_call("call_1", "read_file", {"path": "README.md"}),
            MockLLM.tool_call("call_2", "read_file", {"path": "/no/such/file.txt"}),
            MockLLM.final("这是一个 mock 演示：我读到了文件内容，也演示了一次工具错误被捕获。"),
        ]
    )


def main() -> None:
    ap = argparse.ArgumentParser(description="从零实现 AI Agent 主循环示例")
    ap.add_argument("--task", default="读取 README.md 并总结这个项目")
    ap.add_argument("--mock", action="store_true", help="使用 MockLLM 离线运行")
    ap.add_argument("--model", default=os.environ.get("MODEL", "gpt-4o-mini"))
    ap.add_argument("--deadline", type=float, default=120.0, help="总墙钟 deadline（秒）")
    ap.add_argument("--max-steps", type=int, default=10, help="最大迭代轮数")
    ap.add_argument("--no-shell", action="store_true", help="不注册 run_shell 工具")
    args = ap.parse_args()

    if args.mock:
        llm = build_mock()
    else:
        base_url = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")
        api_key = os.environ.get("OPENAI_API_KEY", "")
        if not api_key:
            sys.exit("缺少 OPENAI_API_KEY，或改用 --mock 离线运行")
        llm = OpenAICompatClient(base_url, api_key, args.model)

    # 观测主循环：打印每一步、每次 LLM 调用、每个工具结果
    hooks = Hooks(
        on_step=lambda s: print(f"\n== step {s} =="),
        on_llm=lambda r: print(
            f"  LLM: tool_calls={[tc.name for tc in r.tool_calls]} "
            f"content={(r.content or '')[:60]!r}"
        ),
        on_tool=lambda tr: print(
            f"  工具 {tr.name}: ok={tr.ok} 耗时={tr.elapsed_ms}ms "
            f"输出={(tr.output or '')[:60]!r} 错误={tr.error!r}"
        ),
    )

    agent = Agent(
        llm=llm,
        tools=build_tools(include_shell=not args.no_shell),
        system_prompt="你是一个命令行助手，用中文回答，需要时使用工具。",
        budget=Budget(deadline=args.deadline, max_steps=args.max_steps),
        hooks=hooks,
    )

    result = agent.run(args.task)

    print("\n===== 结果 =====")
    print(f"stop_reason={result.stop_reason}  steps={result.steps}  wall_time={result.wall_time_ms}ms")
    u = result.usage
    print(f"tokens: prompt={u.prompt_tokens}  completion={u.completion_tokens}  total={u.total_tokens}")
    print("content:", result.content)

    if hasattr(llm, "close"):
        llm.close()


if __name__ == "__main__":
    main()
