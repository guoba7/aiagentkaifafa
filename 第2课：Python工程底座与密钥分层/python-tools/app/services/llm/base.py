"""LLM provider abstraction."""

from abc import ABC, abstractmethod
from typing import Any

from pydantic import BaseModel


class ChatMessage(BaseModel):
    role: str
    content: str


class LLMResponse(BaseModel):
    content: str
    model: str = ""
    usage: dict[str, int] | None = None
    raw: dict[str, Any] | None = None


class LLMError(Exception):
    """Raised when a provider call fails."""


class LLMProvider(ABC):
    @abstractmethod
    async def chat(self, messages: list[ChatMessage], **kwargs: Any) -> LLMResponse:
        ...
