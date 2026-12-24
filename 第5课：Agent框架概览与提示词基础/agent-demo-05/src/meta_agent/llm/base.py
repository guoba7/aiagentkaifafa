"""统一 LLM provider 抽象层。

第三方只需继承 ``BaseLLMProvider`` 实现 ``generate`` / ``stream``，
再用 ``@register_provider("名字")`` 装饰，即可被工厂发现并接入。
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Iterator

from langchain_core.messages import AIMessage, BaseMessage, SystemMessage


def tools_to_schemas(tools) -> list[dict]:
    """把 langchain 工具转成统一 schema：[{name, description, parameters}]。

    provider 内部各自适配到自家 SDK 的工具格式。
    """
    from langchain_core.utils.function_calling import convert_to_openai_tool

    schemas: list[dict] = []
    for t in tools:
        fn = convert_to_openai_tool(t)["function"]
        schemas.append(
            {
                "name": fn["name"],
                "description": fn.get("description", ""),
                "parameters": fn.get("parameters", {}),
            }
        )
    return schemas


def content_to_text(content) -> str:
    """把 langchain 消息 content（str 或多模态 list）规整成纯文本。"""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") == "text":
                parts.append(block.get("text", ""))
        return "".join(parts)
    return str(content)


class BaseLLMProvider(ABC):
    """统一 provider 抽象：屏蔽各家 SDK 差异。"""

    name: str = "base"

    @abstractmethod
    def generate(self, messages: list[BaseMessage], **kwargs) -> str:
        """同步生成完整回复。"""

    @abstractmethod
    def stream(self, messages: list[BaseMessage], **kwargs) -> Iterator[str]:
        """流式生成，逐段 yield 文本。"""

    def generate_with_tools(
        self, messages: list[BaseMessage], tools: list[dict], **kwargs
    ) -> AIMessage:
        """带工具调用生成。默认降级为纯文本（第三方 provider 可覆盖）。"""
        text = self.generate(messages, **kwargs)
        return AIMessage(content=text)

    def _split_system(
        self, messages: list[BaseMessage]
    ) -> tuple[str | None, list[BaseMessage]]:
        """抽出 system 消息（若有），其余按原序返回。"""
        system = None
        rest: list[BaseMessage] = []
        for m in messages:
            if isinstance(m, SystemMessage) and system is None:
                system = content_to_text(m.content)
            else:
                rest.append(m)
        return system, rest


_PROVIDER_REGISTRY: dict[str, type[BaseLLMProvider]] = {}


def register_provider(name: str):
    """装饰器：把 provider 类注册进工厂（第三方接入点）。"""

    def decorator(cls: type[BaseLLMProvider]) -> type[BaseLLMProvider]:
        cls.name = name
        _PROVIDER_REGISTRY[name] = cls
        return cls

    return decorator


def get_provider_class(name: str) -> type[BaseLLMProvider] | None:
    return _PROVIDER_REGISTRY.get(name)


def available_providers() -> list[str]:
    return sorted(_PROVIDER_REGISTRY)
