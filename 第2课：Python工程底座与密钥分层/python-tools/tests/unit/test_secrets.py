from app.core.secrets import get_secret


def test_get_secret_prefers_env(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "env-value")
    assert get_secret("LLM_API_KEY") == "env-value"


def test_get_secret_returns_default(monkeypatch):
    monkeypatch.delenv("LLM_MODEL", raising=False)
    assert get_secret("LLM_MODEL", "gpt-4o-mini") == "gpt-4o-mini"
