from meta_agent.agents import AgentRegistry, AgentSpec


def _spec(name: str = "t") -> AgentSpec:
    return AgentSpec(name=name, role="r", system_prompt="s")


def test_register_and_list():
    r = AgentRegistry()
    r.register(_spec("a"))
    r.register(_spec("b"))
    assert r.list() == ["a", "b"]


def test_get_missing():
    assert AgentRegistry().get("nope") is None


def test_persist_and_reload(tmp_path):
    p = str(tmp_path / "agents.json")
    r = AgentRegistry(path=p)
    r.register(_spec("x"))
    r2 = AgentRegistry(path=p)
    assert r2.list() == ["x"]
    assert r2.get("x").role == "r"
