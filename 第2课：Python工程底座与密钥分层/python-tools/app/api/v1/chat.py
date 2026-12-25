"""Chat endpoint demonstrating risk-controlled LLM invocation."""

from functools import lru_cache

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.core.response import ok
from app.risk.policy import RiskPolicy
from app.services.llm.base import ChatMessage
from app.services.llm.factory import get_llm_provider
from app.services.llm.guard import GuardedLLM

router = APIRouter()


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)
    key: str = Field(default="default", description="identifier used for rate limiting")


@lru_cache
def get_guard() -> GuardedLLM:
    return GuardedLLM(get_llm_provider(), RiskPolicy())


@router.post("/chat")
async def chat(req: ChatRequest, guard: GuardedLLM = Depends(get_guard)):
    messages = [ChatMessage(role="user", content=req.message)]
    result = await guard.chat(req.key, messages)
    return ok({"reply": result.content, "model": result.model})


@router.post("/chat/authorService")
async def authorService(req: ChatRequest, guard: GuardedLLM = Depends(get_guard)):
    messages = [ChatMessage(role="user", content=req.message)]
    result = await guard.chat(req.key, messages)
    return ok({"reply": result.content, "model": result.model})

# TODO: add more endpoints

