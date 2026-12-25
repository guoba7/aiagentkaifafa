def test_request_id_propagates(client):
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    assert "X-Request-ID" in resp.headers


def test_validation_error_format(client):
    resp = client.get("/api/v1/users/not-an-int")
    assert resp.status_code == 422
    body = resp.json()
    assert body["code"] == 10001
    assert body["message"] == "validation error"


def test_chat_without_key_returns_503(client, monkeypatch):
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    from app.api.v1.chat import get_guard

    get_guard.cache_clear()
    resp = client.post("/api/v1/chat", json={"message": "hi"})
    assert resp.status_code == 503
    assert resp.json()["code"] == 20001
