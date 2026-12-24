"""provider 抽象层。导入内置 provider 触发自注册。"""
from .base import BaseLLMProvider, available_providers, register_provider
from .factory import create_provider

# 触发内置 provider 的 @register_provider 装饰器
from . import anthropic_provider  # noqa: F401
from . import deepseek_provider  # noqa: F401
from . import mock_provider  # noqa: F401
from . import ollama_provider  # noqa: F401
from . import openai_provider  # noqa: F401

__all__ = ["BaseLLMProvider", "create_provider", "available_providers", "register_provider"]
