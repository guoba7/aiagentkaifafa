"""对话接口：SSE 流式返回，并在「写操作确认」时中断等待人确认（第 3 课）。

流式原理：
用 graph.astream_events(version="v2") 遍历图运行全过程事件，从中挑两类：
- on_chat_model_stream：LLM 逐 token 产出 → 下发 token 事件（流式的核心）。
- on_chain_end（retrieve 节点）：检索节点结束 → 下发 context 事件。

写操作确认（第 3 课）：
图跑到 confirm 节点会 interrupt() 暂停。astream_events 此时自然结束迭代；
迭代结束后用 graph.get_state 检查是否有待确认的 interrupt，若有则下发
pending_action 事件（含 thread_id），前端据此弹出「确认/取消」，再 POST /confirm
用 Command(resume=...) 恢复执行。这样「读操作流式直出、写操作先确认」在同一接口完成。

量化指标：TTFB（首 token 延迟）、总耗时，与 run_id 一起写追踪（数字说话）。
"""
import json
import time
import uuid

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.auth.audit import log as audit_log
from app.auth.deps import Tenant, get_tenant
from app.auth.quota import consume as consume_quota
from app.config import get_settings
from app.core.runtime import graph, tracer

router = APIRouter()


class ChatRequest(BaseModel):
    """POST /chat 的请求体。pydantic 自动做参数校验。"""
    question: str                # 用户问题（必填）
    session_id: str | None = None  # 会话 id（可选，多轮对话归组，也是 thread_id）
    domain: str | None = None    # 领域（外壳切换）：consulting / sales，默认取配置


def _sse(event: str, data: dict) -> str:
    """把 (事件名, 数据) 拼成一条 SSE 消息。ensure_ascii=False 保证中文原样输出。"""
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.post("/chat")
async def chat(req: ChatRequest, tenant: Tenant = Depends(get_tenant)):
    """发起一次流式对话。写操作会先下发 pending_action 等待确认。"""

    settings = get_settings()
    # 配额：仅鉴权模式下消耗；超限拦截并审计（第 7 课）。
    if settings.auth_enabled:
        ok = await consume_quota(tenant.id)
        if not ok:
            await audit_log("quota_exceeded", tenant.id, {"question": req.question})
            raise HTTPException(status_code=429, detail="配额已用完")

    async def event_stream():
        # thread_id = session_id（LangGraph checkpoint 的隔离键）；无则新生成。
        thread_id = req.session_id or uuid.uuid4().hex
        run_id = uuid.uuid4().hex
        domain = req.domain or settings.default_domain
        config = {"configurable": {"thread_id": thread_id}}
        initial_state = {
            "question": req.question,
            "domain": domain,
            "run_id": run_id,
            "session_id": thread_id,
            "tenant_id": tenant.id,
            "user_id": tenant.name,
        }
        start = time.perf_counter()
        ttfb_ms: int | None = None
        retrieved_ids: list[int] = []
        answer_parts: list[str] = []

        try:
            async for event in graph.astream_events(initial_state, config=config, version="v2"):
                kind = event["event"]

                if kind == "on_chain_end" and event.get("name") == "retrieve":
                    docs = event["data"]["output"].get("retrieved_docs", [])
                    retrieved_ids = [d["chunk_id"] for d in docs]
                    yield _sse(
                        "context",
                        {
                            "count": len(docs),
                            "chunks": [
                                {"id": d["chunk_id"], "content": d["content"][:80]}
                                for d in docs
                            ],
                        },
                    )

                elif kind == "on_chat_model_stream":
                    chunk = event["data"]["chunk"]
                    text = chunk.content if isinstance(chunk.content, str) else ""
                    if text:
                        if ttfb_ms is None:
                            ttfb_ms = int((time.perf_counter() - start) * 1000)
                        answer_parts.append(text)
                        yield _sse("token", {"text": text})

            # 迭代结束：检查是否因 interrupt 暂停（写操作待确认）。
            state = await graph.aget_state(config)
            if state.next and state.tasks and state.tasks[0].interrupts:
                action = state.tasks[0].interrupts[0].value
                yield _sse(
                    "pending_action",
                    {"thread_id": thread_id, "tool": action["tool"], "args": action["args"]},
                )
                return

            # 无中断 → 正常完成：统计耗时、写追踪、下发 done。
            total_ms = int((time.perf_counter() - start) * 1000)
            if ttfb_ms is None:
                ttfb_ms = total_ms
            answer = "".join(answer_parts)
            await tracer.finish(
                run_id=run_id, session_id=thread_id, question=req.question,
                answer=answer, retrieved_chunk_ids=retrieved_ids,
                ttfb_ms=ttfb_ms, total_ms=total_ms,
            )
            yield _sse("done", {
                "run_id": run_id, "thread_id": thread_id,
                "ttfb_ms": ttfb_ms, "total_ms": total_ms,
                "retrieved_count": len(retrieved_ids),
            })
        except Exception as exc:  # noqa: BLE001 —— 流内错误也走 SSE，前端可展示
            yield _sse("error", {"message": str(exc)})

    return StreamingResponse(event_stream(), media_type="text/event-stream")
