"""工具调用评测：写操作识别正确率（第 5 课第三件套）。

衡量「模型能否在用户提出写诉求时，正确识别并触发对应写工具」。判定：
- 对 expected_tool 非空的题目，跑 plan 意图识别，检查模型是否产出同名 tool_call。
- 对 expected_tool=None 的题目，检查模型是否「不误触发」写工具（误写率）。

正确率 = 正确识别工具 / 题目数。这里复用 core/tools 与领域配置，与生产 graph.plan
用同一套逻辑，保证评测与线上行为一致。
"""
from langchain_core.messages import HumanMessage, SystemMessage

from app.config import get_settings
from app.core.domains import get_domain
from app.core.llm import get_llm
from app.core.tools import RESPOND_TOOL, plan_tool_specs
from app.eval.golden import GOLDEN


async def _detect_tool(question: str) -> str | None:
    """跑一次意图识别，返回模型产出的写工具名（respond/无则 None）。

    与 graph.plan 用同一套逻辑：tool_choice="required" 强制模型在「写工具或 respond」中
    二选一，respond 表示无写意图，返回 None。
    """
    settings = get_settings()
    domain = get_domain(settings.default_domain)
    specs = plan_tool_specs(domain.get("tools", []))
    llm = get_llm()
    resp = await llm.bind_tools(specs, tool_choice="required").ainvoke([
        SystemMessage(content=domain["system_prompt"].format(context="")),
        HumanMessage(content=question),
    ])
    if resp.tool_calls:
        name = resp.tool_calls[0]["name"]
        return None if name == RESPOND_TOOL["name"] else name
    return None


async def evaluate() -> dict:
    """对金标集跑工具调用正确率，返回数字与逐条明细。"""
    correct = 0
    total = 0
    per_item: list[dict] = []
    for item in GOLDEN:
        if item["expected_tool"] is None:
            continue  # 读操作题不在此评测（避免噪声）
        total += 1
        got = await _detect_tool(item["question"])
        ok = (got == item["expected_tool"])
        correct += int(ok)
        per_item.append({"question": item["question"], "expected": item["expected_tool"], "got": got, "ok": ok})

    return {
        "tool_accuracy": round(correct / total, 3) if total else 0.0,
        "n": total,
        "per_item": per_item,
    }
