from __future__ import annotations

import sys
from pathlib import Path

import pytest
from langchain_core.messages import BaseMessage, SystemMessage

# 未 pip install -e 时也能 import
SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from meta_agent.llm.base import BaseLLMProvider  # noqa: E402
from meta_agent.llm.mock_provider import MockProvider  # noqa: E402


class OptimizerMockProvider(BaseLLMProvider):
    """上下文感知 mock：按 system 提示词返回不同结果，驱动优化循环。"""

    def generate(self, messages: list[BaseMessage], **kwargs) -> str:
        sys_text = "".join(m.content for m in messages if isinstance(m, SystemMessage))
        if "优化专家" in sys_text:
            return '["候选提示词A", "候选提示词B"]'
        if "评测员" in sys_text:
            return "0.8"
        return "输出:" + messages[-1].content

    def stream(self, messages: list[BaseMessage], **kwargs):
        yield self.generate(messages, **kwargs)


@pytest.fixture
def mock_provider() -> MockProvider:
    return MockProvider()


@pytest.fixture
def optimizer_mock() -> OptimizerMockProvider:
    return OptimizerMockProvider()
