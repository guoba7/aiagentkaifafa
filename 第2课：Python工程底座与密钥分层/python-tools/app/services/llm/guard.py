"""Risk-controlled, audit-logged LLM invocation."""

from typing import Any

from loguru import logger

from app.core.exceptions import AppError, ErrorCode
from app.risk.policy import RiskPolicy
from app.services.llm.base import ChatMessage, LLMError, LLMProvider, LLMResponse


class GuardedLLM:
    def __init__(self, provider: LLMProvider, policy: RiskPolicy) -> None:
        self.provider = provider
        self.policy = policy

    async def chat(self, key: str, messages: list[ChatMessage], **kwargs: Any) -> LLMResponse:
        prompt = "".join(m.content for m in messages)
        risk = self.policy.evaluate(key, prompt)
        if not risk.allowed:
            logger.warning("llm request blocked by risk policy", key=key, risk=risk.to_dict())
            raise AppError(
                ErrorCode.RISK_BLOCKED,
                risk.reason,
                http_status=403,
                data=risk.to_dict(),
            )

        try:
            response = await self.provider.chat(messages, **kwargs)
        except LLMError as exc:
            logger.error("llm provider error", key=key, error=str(exc))
            raise AppError(
                ErrorCode.LLM_ERROR,
                "llm provider error",
                http_status=502,
                data={"detail": str(exc)},
            ) from exc

        # Audit log — never log full prompt/response content (may contain secrets).
        logger.info(
            "llm request completed",
            key=key,
            model=response.model,
            usage=response.usage,
        )
        return response
