"""运行时编排：LangGraph 状态机（检索 → 意图 → [确认] → 执行 → 生成）。

流程（第 3 课起加入写操作确认，human-in-the-loop）：
    retrieve ─► plan ──┬─(无写意图)──► generate ─► END
                       └─(有写意图)──► confirm ─► execute ─► generate ─► END

设计原理：
1. plan 节点用「带工具的 LLM」判断用户是否在请求写操作（下单/改数据/约时间）：
   有 tool_call → 进入 confirm；无 → 直接生成。这样读操作零摩擦，写操作才打断。
2. confirm 节点调用 LangGraph 的 interrupt() 暂停，把「拟执行的动作」抛给外部
   （api/chat.py 捕获后作为 SSE 事件推给前端）。用户点确认后，api/confirm.py 用
   Command(resume=...) 恢复执行，interrupt() 返回用户的确认结果。
3. execute 节点在「确认通过」后才真正落库（写工具副作用），未确认绝不写。
4. 用 InMemorySaver 做 checkpointer：interrupt 依赖状态持久化，无 checkpointer 会直接报错。
   （单进程教学用内存即可；生产应换持久化 checkpointer，如 Postgres。）

流式要点：generate 节点用 llm.astream() 逐 token 产出，既拼 answer 存状态，
又因 streaming=True 触发 on_chat_model_stream 回调，供 astream_events 捕获 token 流。
"""
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from app.config import get_settings
from app.core.domains import get_domain
from app.core.llm import get_llm
from app.core.state import GraphState
from app.core.tools import RESPOND_TOOL, execute_tool, plan_tool_specs
from app.retrieval.vector_store import VectorStore


def _build_context(docs: list[dict]) -> str:
    """把检索到的分块拼成带编号的上下文文本，便于模型引用（如「根据[1]」）。"""
    return "\n\n".join(f"[{i + 1}] {d['content']}" for i, d in enumerate(docs))


def _route_after_plan(state: GraphState) -> str:
    """plan 之后的边：有拟执行写操作 → confirm，否则 → generate。"""
    return "confirm" if state.get("pending_action") else "generate"


def build_graph(vector_store: VectorStore):
    """构建并编译 LangGraph 状态机，返回 (compiled_graph, checkpointer)。

    vector_store 通过参数注入便于测试；checkpointer 一并返回，供 api/confirm 恢复时
    用同一份状态（否则 interrupt 无法恢复）。
    """
    llm = get_llm()  # 真实 DeepSeek 或 mock（都支持 bind_tools）
    checkpointer = InMemorySaver()

    # ---- 节点 1：检索 ----
    async def retrieve(state: GraphState) -> dict:
        """读入用户问题，在所属领域内检索 top-k 分块，写入 retrieved_docs。

        按 domain 限定检索范围：咨询问题只在咨询知识库检索，销售只在销售库，
        实现外壳切换时的知识物理隔离。
        """
        domain = state.get("domain", get_settings().default_domain)
        docs = await vector_store.search(state["question"], top_k=4, doc_id=domain)
        return {"retrieved_docs": docs}

    # ---- 节点 2：意图识别（是否请求写操作）----
    async def plan(state: GraphState) -> dict:
        """用带工具的 LLM 判断用户意图：写工具 tool_call → pending_action。

        原理：tool_choice="required" 强制模型必选一个工具（写工具或 respond 占位），
        把「读 vs 写」变成确定性二选一，避免模型面对写诉求时反问而非产出 tool_call。
        respond → 无写意图直出；其余写工具 → 记录 pending_action 进入确认回环。
        """
        domain = get_domain(state.get("domain", get_settings().default_domain))
        # 领域允许的写工具 + respond 占位工具（外壳切换：不同领域工具集不同）。
        specs = plan_tool_specs(domain.get("tools", []))
        messages = [
            SystemMessage(content=domain["system_prompt"].format(context="")),
            HumanMessage(content=state["question"]),
        ]
        resp = await llm.bind_tools(specs, tool_choice="required").ainvoke(messages)
        if resp.tool_calls:
            tc = resp.tool_calls[0]
            if tc["name"] != RESPOND_TOOL["name"]:
                return {
                    "pending_action": {
                        "tool": tc["name"],
                        "args": tc.get("args", {}),
                    }
                }
        return {"pending_action": None}

    # ---- 节点 3：写操作确认（interrupt 人机回环）----
    def confirm(state: GraphState) -> dict:
        """把拟执行动作抛给外部等待用户确认；resume 后返回确认结果。

        首次进入时 interrupt() 暂停并把 pending_action 作为 value 抛给调用方；
        用户确认后，Command(resume={"approved": True/False}) 让本节点从 interrupt()
        处恢复，返回值即用户决定，写入 approval。
        """
        approval = interrupt(state["pending_action"])
        return {"approval": approval}

    # ---- 节点 4：执行写操作（确认通过后）----
    async def execute(state: GraphState) -> dict:
        """仅当用户确认通过才执行写工具，返回结果文本；拒绝则记录已取消。"""
        approval = state.get("approval") or {}
        if approval.get("approved"):
            action = state["pending_action"]
            result = execute_tool(action["tool"], action["args"])
            return {"tool_result": result}
        return {"tool_result": "用户已取消该写操作，未产生任何变更。"}

    # ---- 节点 5：生成最终回答 ----
    async def generate(state: GraphState, config: RunnableConfig) -> dict:
        """把检索上下文（及写操作结果）拼进系统提示词，流式生成最终 answer。

        config 必须显式传给 llm.astream：LangGraph 在 Python ≤ 3.10 下不会把 callback
        管理器（astream_events 捕获 on_chat_model_stream 事件的来源）经 contextvars 自动
        传播进节点内的子 runnable 调用；不传则 token 事件丢失，前端收不到任何内容、一直空转。
        """
        domain = get_domain(state.get("domain", get_settings().default_domain))
        context = _build_context(state.get("retrieved_docs", []))
        tool_note = f"\n\n【写操作结果】\n{state['tool_result']}" if state.get("tool_result") else ""
        messages = [
            SystemMessage(content=domain["system_prompt"].format(context=context) + tool_note),
            HumanMessage(content=state["question"]),
        ]
        parts: list[str] = []
        async for chunk in llm.astream(messages, config=config):
            parts.append(chunk.content)
        return {"answer": "".join(parts)}

    # ---- 组装图 ----
    builder = StateGraph(GraphState)
    builder.add_node("retrieve", retrieve)
    builder.add_node("plan", plan)
    builder.add_node("confirm", confirm)
    builder.add_node("execute", execute)
    builder.add_node("generate", generate)

    builder.add_edge(START, "retrieve")
    builder.add_edge("retrieve", "plan")
    builder.add_conditional_edges("plan", _route_after_plan, {"confirm": "confirm", "generate": "generate"})
    builder.add_edge("confirm", "execute")
    builder.add_edge("execute", "generate")
    builder.add_edge("generate", END)

    return builder.compile(checkpointer=checkpointer), checkpointer
