"""DeepSeek provider（OpenAI 兼容接口）。"""
from __future__ import annotations

from ..config import settings
from .base import register_provider
from .openai_provider import OpenAIProvider


@register_provider("deepseek")
class DeepSeekProvider(OpenAIProvider):
    """DeepSeek 使用 OpenAI 兼容协议，直接复用 OpenAIProvider 的实现。

    base_url 指向 https://api.deepseek.com，模型默认 deepseek-chat。
    """

    name = "deepseek"

    def __init__(
        self,
        model: str | None = None,
        api_key: str | None = None,
        base_url: str | None = None,
    ):
        api_key = api_key if api_key is not None else settings.deepseek_api_key
        if not api_key:
            raise ValueError(
                "未配置 DEEPSEEK_API_KEY。请在 .env 中设置（cp .env.example .env 后填写），"
                "或改用其它 provider：META_AGENT_PROVIDER=mock|ollama|openai|anthropic"
            )
        super().__init__(
            model=model or settings.deepseek_model,
            api_key=api_key,
            base_url=base_url or "https://api.deepseek.com",
        )
