import pytest
from fastapi.testclient import TestClient

from meta_agent import MetaAgent
from meta_agent.llm import create_provider
from meta_agent.server import create_app


def test_chat(mock_provider):
    a = MetaAgent(provider=mock_provider)
    assert "[mock]" in a.chat("你好")


def test_stream_chat(mock_provider):
    a = MetaAgent(provider=mock_provider)
    text = "".join(a.stream_chat("流式测试"))
    assert "[mock]" in text


def test_build_agent_and_invoke():
    p = create_provider(
        "mock",
        responses=[
            '{"name":"translator","role":"翻译","system_prompt":"你是翻译","tools":[],"temperature":0.3}'
        ],
    )
    a = MetaAgent(provider=p)
    spec = a.build_agent("做个翻译")
    assert spec.name == "translator"
    assert a.list_agents() == ["translator"]
    # 脚本响应耗尽后走 echo
    assert a.invoke_agent("translator", "你好") == "[mock] 收到: 你好"


def test_invoke_missing_agent_raises(mock_provider):
    a = MetaAgent(provider=mock_provider)
    with pytest.raises(ValueError):
        a.invoke_agent("不存在", "x")


def test_optimize_prompt(optimizer_mock):
    a = MetaAgent(provider=optimizer_mock)
    r = a.optimize_prompt(
        "基础提示", "任务", [{"input": "in", "expected": "out"}],
        max_iter=1, threshold=0.0, n_candidates=2,
    )
    assert "best_prompt" in r


def test_http_chat_sse(mock_provider):
    client = TestClient(create_app(MetaAgent(provider=mock_provider)))
    r = client.post("/chat", json={"message": "你好", "thread_id": "t1"})
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/event-stream")
    assert "data:" in r.text


def test_http_build_and_list():
    p = create_provider(
        "mock",
        responses=[
            '{"name":"t","role":"r","system_prompt":"s","tools":[],"temperature":0.3}'
        ],
    )
    client = TestClient(create_app(MetaAgent(provider=p)))
    r = client.post("/agents/build", json={"requirement": "x"})
    assert r.json()["agent_spec"]["name"] == "t"
    assert client.get("/agents").json() == {"agents": ["t"]}


def test_http_optimize(mock_provider):
    client = TestClient(create_app(MetaAgent(provider=mock_provider)))
    r = client.post(
        "/optimize",
        json={
            "base_prompt": "x",
            "task": "y",
            "eval_set": [{"input": "a", "expected": "b"}],
            "max_iter": 1,
        },
    )
    assert "best_prompt" in r.json()


def test_sqlite_checkpointer(tmp_path, mock_provider):
    # 回归：SqliteSaver.from_conn_string 是 context manager，不能直接当 saver 用
    db = str(tmp_path / "cp.sqlite")
    a = MetaAgent(provider=mock_provider, sqlite_path=db)
    a.chat("你好", thread_id="sqlite-1")
    a.chat("记得我吗？", thread_id="sqlite-1")
    # 流式路径也能走通（此前在 sqlite 下会因 context manager 报错）
    assert "[mock]" in "".join(a.stream_chat("流式", thread_id="sqlite-2"))
