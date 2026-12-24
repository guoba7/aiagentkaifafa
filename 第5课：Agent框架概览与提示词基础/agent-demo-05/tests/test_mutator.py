from meta_agent.llm import create_provider
from meta_agent.prompt_optimizer.mutator import mutate_prompts, parse_json_list


def test_parse_json_list_plain():
    assert parse_json_list('["a", "b"]') == ["a", "b"]


def test_parse_json_list_codeblock():
    assert parse_json_list('```json\n["a", "b"]\n```') == ["a", "b"]


def test_mutate_parses_json():
    p = create_provider("mock", responses=['["版本1", "版本2"]'])
    assert mutate_prompts("基础", "任务", p, n=2) == ["版本1", "版本2"]


def test_mutate_fallback_on_bad_output():
    # echo 输出无法解析 → 走兜底：基础提示词 + 后缀变体
    p = create_provider("mock")
    out = mutate_prompts("基础提示", "任务", p, n=2)
    assert len(out) == 2
    assert out[0] == "基础提示"
