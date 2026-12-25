"""图状态：LangGraph 运行时在各节点间流转的数据结构。

原理：
LangGraph 用一个「状态」（State）在各节点间传递数据，每个节点读状态、返回对状态的
增量更新（部分字段）。用 TypedDict 声明（而非 pydantic），LangGraph 会按 key 维护
状态通道，并对同名 key 做归并（默认后写覆盖）。

为什么放 core 而非 graph 内：
state 是「节点之间的契约」，独立成文件让新增节点（第 3 课写操作确认）时能清楚看到
要在哪里加字段。写操作确认新增了 pending_action / approval / tool_result 三个字段，
承载「拟执行的写操作 → 人确认的结果 → 工具执行结果」的完整链路。
"""
from typing import TypedDict


class GraphState(TypedDict, total=False):
    """图状态。total=False 表示字段均可选，节点只返回自己负责的字段即可。

    字段：
    - question: 用户原始问题（入口输入）。
    - domain: 领域标识（consulting / sales），决定系统提示词与可用工具（第 8 课）。
    - run_id / session_id: 追踪与多轮归组标识，随状态流转便于确认后回写追踪。
    - tenant_id / user_id: 多租户与权限标识（第 7 课），落库审计用。
    - retrieved_docs: 检索到的分块列表（retrieve 节点产出）。
    - pending_action: 拟执行的写操作（plan 节点产出，confirm 节点消费）。
    - approval: 人对写操作的确认结果（confirm 节点经 interrupt 拿到的 resume 值）。
    - tool_result: 写工具执行结果文本（execute 节点产出，generate 节点拼进回答）。
    - answer: 最终回答（generate 节点产出）。
    """
    question: str
    domain: str
    run_id: str
    session_id: str
    tenant_id: str
    user_id: str
    retrieved_docs: list[dict]
    pending_action: dict | None
    approval: dict | None
    tool_result: str | None
    answer: str
