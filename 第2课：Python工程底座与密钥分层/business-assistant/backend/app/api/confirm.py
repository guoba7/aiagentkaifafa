"""确认接口：恢复被 interrupt 暂停的写操作（第 3 课 human-in-the-loop）。

原理：
POST /chat 在写操作处下发 pending_action 后暂停；用户点「确认/取消」后前端调本接口，
用 LangGraph 的 Command(resume={"approved": bool}) 恢复图运行——confirm 节点从
interrupt() 处继续，拿到用户决定，随后 execute 节点按决定落库，generate 节点流式生成
最终回答。这里同样走 SSE，把恢复后 generate 的 token 流 + done 推给前端。

权限（第 7 课）：执行写操作需要 operator 及以上角色；viewer 确认会被 403 拦截并审计。
"""
import json
import time
import uuid

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from langgraph.types import Command
from pydantic import BaseModel

from app.auth.audit import log as audit_log
from app.auth.deps import Tenant, get_tenant
from app.auth.rbac import can_write
from app.config import get_settings
from app.core.runtime import graph, tracer

router = APIRouter()


class ConfirmRequest(BaseModel):
    """POST /confirm 的请求体。"""
    thread_id: str   # 与 /chat 下发的 pending_action.thread_id 对应
    approved: bool   # 用户是否确认执行写操作


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.post("/confirm")
async def confirm(req: ConfirmRequest, tenant: Tenant = Depends(get_tenant)):
    """恢复一个待确认的写操作。viewer 越权会被拦截（第 7 课 RBAC）。"""
    if get_settings().auth_enabled and not can_write(tenant.role):
        await audit_log("write_denied", tenant.id, {"thread_id": req.thread_id, "reason": "role=viewer"})
        raise HTTPException(status_code=403, detail="当前角色无权执行写操作")

    config = {"configurable": {"thread_id": req.thread_id}}

    async def event_stream():
        start = time.perf_counter()
        ttfb_ms: int | None = None
        answer_parts: list[str] = []
        try:
            # 取暂停时的状态，拿 run_id / question / 拟执行动作，用于恢复后的追踪与审计。
            state = await graph.aget_state(config)
            if not (state.next and state.tasks and state.tasks[0].interrupts):
                yield _sse("error", {"message": "没有待确认的操作（thread_id 不存在或已完成）"})
                return
            action = state.tasks[0].interrupts[0].value
            run_id = (state.values or {}).get("run_id", uuid.uuid4().hex)
            question = (state.values or {}).get("question", "")
            session_id = (state.values or {}).get("session_id", req.thread_id)

            # 恢复执行：Command(resume=...) 让 confirm 节点的 interrupt() 返回此值。
            async for event in graph.astream_events(
                Command(resume={"approved": req.approved}), config=config, version="v2"
            ):
                if event["event"] == "on_chat_model_stream":
                    chunk = event["data"]["chunk"]
                    text = chunk.content if isinstance(chunk.content, str) else ""
                    if text:
                        if ttfb_ms is None:
                            ttfb_ms = int((time.perf_counter() - start) * 1000)
                        answer_parts.append(text)
                        yield _sse("token", {"text": text})

            total_ms = int((time.perf_counter() - start) * 1000)
            answer = "".join(answer_parts)
            # 写操作审计：记录确认/取消结果（第 3 课 + 第 7 课）。
            status = "confirmed" if req.approved else "cancelled"
            await tracer.record_action(
                run_id=run_id, tool=action["tool"], args=action.get("args", {}), status=status,
            )
            await audit_log(
                "write_confirmed" if req.approved else "write_cancelled",
                tenant.id,
                {"run_id": run_id, "tool": action["tool"], "approved": req.approved},
            )
            # 写追踪：把最终回答与耗时落 runs 表（数字说话）。
            await tracer.finish(
                run_id=run_id, session_id=session_id, question=question,
                answer=answer, retrieved_chunk_ids=[],
                ttfb_ms=ttfb_ms or total_ms, total_ms=total_ms,
            )
            yield _sse("done", {
                "run_id": run_id, "thread_id": req.thread_id,
                "approved": req.approved, "status": status,
                "ttfb_ms": ttfb_ms or total_ms, "total_ms": total_ms,
            })
        except Exception as exc:  # noqa: BLE001
            yield _sse("error", {"message": str(exc)})

    return StreamingResponse(event_stream(), media_type="text/event-stream")
