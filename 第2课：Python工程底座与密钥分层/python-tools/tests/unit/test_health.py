def test_health(client):
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["data"]["status"] == "ok"


def test_get_user(client):
    resp = client.get("/api/v1/users/1")
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["data"]["id"] == 1


def test_get_user_not_found(client):
    resp = client.get("/api/v1/users/0")
    assert resp.status_code == 404
    body = resp.json()
    assert body["code"] == 10002
    assert body["data"] is None
