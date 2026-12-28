"""后端分发：根据 settings.yaml 选择 mock 或 real 后端，并执行工具白名单双重鉴权。"""
import os

from tools.errors import ToolPermissionError

SKILL_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SETTINGS_PATH = os.path.join(SKILL_ROOT, "config", "settings.yaml")

# 系统工具白名单：仅允许用户查询、优惠券查询与发券执行三类原子能力
SYSTEM_TOOL_WHITELIST = frozenset({"user_query", "coupon_query", "coupon_issue_tool"})


def load_settings():
    """读取两层结构的 settings.yaml（零第三方依赖，兼容 PyYAML 格式）。"""
    with open(SETTINGS_PATH, encoding="utf-8") as f:
        lines = f.read().splitlines()
    data = {}
    section = None
    for raw in lines:
        line = raw.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip())
        key, sep, val = line.strip().partition(":")
        if not sep:
            continue
        val = val.strip().strip('"').strip("'")
        if indent == 0:
            section = key.strip()
            data[section] = {} if val == "" else val
        elif section is not None and isinstance(data.get(section), dict):
            data[section][key.strip()] = val
    return data


def authorize(tool_name, declared_tools):
    """双重校验：工具必须在系统白名单内，且在 Skill 声明清单内。"""
    if tool_name not in SYSTEM_TOOL_WHITELIST:
        raise ToolPermissionError(
            f"工具 {tool_name} 不在系统白名单内：{sorted(SYSTEM_TOOL_WHITELIST)}"
        )
    declared = frozenset(declared_tools or ())
    if tool_name not in declared:
        raise ToolPermissionError(
            f"工具 {tool_name} 未在 Skill 所需工具中声明：{sorted(declared)}"
        )
    return True


def get_backend(declared_tools=None, ledger_file=None):
    """按配置返回 mock / real 后端实例，并绑定 Skill 声明的工具清单供鉴权。"""
    settings = load_settings()
    btype = settings.get("backend", {}).get("type", "mock")
    if declared_tools is None:
        from tools.policy import load_skill_spec
        declared_tools = load_skill_spec().get("tools", [])
    if btype == "mock":
        from tools.mock_backend import MockBackend
        return MockBackend(declared_tools, ledger_file=ledger_file)
    if btype == "real":
        from tools.real_backend import RealBackend
        return RealBackend(settings.get("real", {}), declared_tools)
    raise ValueError(f"未知后端类型: {btype}")
