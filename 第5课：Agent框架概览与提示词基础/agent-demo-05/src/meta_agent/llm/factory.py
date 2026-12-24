"""provider 工厂：按名字（或配置）实例化。"""
from __future__ import annotations

from ..config import settings
from .base import BaseLLMProvider, available_providers, get_provider_class


def create_provider(name: str | None = None, **kwargs) -> BaseLLMProvider:
    name = name or settings.provider
    cls = get_provider_class(name)
    if cls is None:
        raise ValueError(
            f"未知 provider: {name!r}，可用: {available_providers()}"
        )
    return cls(**kwargs)
