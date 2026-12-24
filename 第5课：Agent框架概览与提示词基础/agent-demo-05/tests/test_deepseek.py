import pytest

from meta_agent.llm import available_providers, create_provider


def test_deepseek_registered():
    assert "deepseek" in available_providers()


def test_deepseek_requires_key():
    with pytest.raises(ValueError, match="DEEPSEEK_API_KEY"):
        create_provider("deepseek", api_key="")


def test_deepseek_constructs_with_key():
    p = create_provider("deepseek", api_key="sk-test")
    assert p.name == "deepseek"
    assert p.model == "deepseek-chat"
    # 客户端指向 DeepSeek（OpenAI 兼容）
    assert "deepseek.com" in str(p._client.base_url)
