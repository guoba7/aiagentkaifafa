from meta_agent.nodes.router import detect_intent, route, route_intent


def test_build_command():
    assert detect_intent("/build 翻译 agent")[0] == "build_agent"


def test_optimize_command():
    assert detect_intent("/optimize 提示词")[0] == "optimize_prompt"


def test_build_keyword():
    assert detect_intent("帮我构建一个翻译助手")[0] == "build_agent"


def test_optimize_keyword():
    assert detect_intent("帮我优化一下这个提示词")[0] == "optimize_prompt"


def test_chat_default():
    assert detect_intent("今天天气怎么样")[0] == "chat"


def test_route_from_state():
    assert route({"intent": "build_agent"}) == "build_agent"
    assert route({}) == "chat"


def test_route_intent_reads_last_message():
    from langchain_core.messages import HumanMessage

    state = {"messages": [HumanMessage(content="/build 做个助手")]}
    out = route_intent(state)
    assert out["intent"] == "build_agent"
    assert out["requirement"] == "做个助手"
