"""Build an LLM provider from secrets."""

from app.core.exceptions import AppError, ErrorCode
from app.core.secrets import get_secret
from app.services.llm.base import LLMProvider
from app.services.llm.openai_compat import OpenAICompatProvider


def get_llm_provider() -> LLMProvider:
    api_key = get_secret("LLM_API_KEY")
    if not api_key:
        raise AppError(
            ErrorCode.LLM_ERROR,
            "LLM_API_KEY is not configured",
            http_status=503,
        )
    return OpenAICompatProvider(
        api_key=api_key,
        base_url=get_secret("LLM_API_BASE", "https://api.openai.com/v1"),
        model=get_secret("LLM_MODEL", "gpt-4o-mini"),
    )
