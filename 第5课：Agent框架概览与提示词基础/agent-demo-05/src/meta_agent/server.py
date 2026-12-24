"""HTTP 服务层：FastAPI（REST + SSE 流式），供任意语言调用。"""
from __future__ import annotations

import json

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from .api import MetaAgent
from .config import settings


class ChatRequest(BaseModel):
    message: str
    thread_id: str = "default"


class BuildRequest(BaseModel):
    requirement: str
    thread_id: str = "default"


class OptimizeRequest(BaseModel):
    base_prompt: str
    task: str = ""
    eval_set: list[dict] = Field(default_factory=list)
    max_iter: int = 5
    threshold: float = 0.05
    n_candidates: int = 3


class InvokeRequest(BaseModel):
    name: str
    user_input: str


def create_app(agent: MetaAgent | None = None) -> FastAPI:
    """创建 FastAPI 应用。

    ``agent`` 为 None 时懒加载：首次请求时才实例化 MetaAgent，
    避免 import 时因缺少 API key 而失败（配合模块级 ``app``）。
    """
    _agent = agent

    def get_agent() -> MetaAgent:
        nonlocal _agent
        if _agent is None:
            _agent = MetaAgent(sqlite_path=settings.checkpoint_db_path)
        return _agent

    app = FastAPI(title="Meta-Agent", version="0.1.0")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.post("/chat")
    def chat(req: ChatRequest) -> StreamingResponse:
        a = get_agent()

        def gen():
            for chunk in a.stream_chat(req.message, req.thread_id):
                yield f"data: {json.dumps({'token': chunk}, ensure_ascii=False)}\n\n"
            yield "data: [DONE]\n\n"

        return StreamingResponse(gen(), media_type="text/event-stream")

    @app.post("/agents/build")
    def build(req: BuildRequest) -> dict:
        spec = get_agent().build_agent(req.requirement, req.thread_id)
        return {"agent_spec": spec.model_dump()}

    @app.get("/agents")
    def list_agents() -> dict:
        return {"agents": get_agent().list_agents()}

    @app.post("/agents/invoke")
    def invoke(req: InvokeRequest) -> dict:
        return {"output": get_agent().invoke_agent(req.name, req.user_input)}

    @app.post("/optimize")
    def optimize_prompt(req: OptimizeRequest) -> dict:
        return get_agent().optimize_prompt(
            req.base_prompt,
            req.task,
            req.eval_set,
            max_iter=req.max_iter,
            threshold=req.threshold,
            n_candidates=req.n_candidates,
        )

    return app


app = create_app()
