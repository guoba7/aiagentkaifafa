"""后端分发：根据 settings.yaml 选择 mock 或 real 后端。"""
import os

import yaml

SETTINGS_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "config", "settings.yaml",
)


def load_settings():
    with open(SETTINGS_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)


def get_backend():
    settings = load_settings()
    btype = settings.get("backend", {}).get("type", "mock")
    if btype == "mock":
        from tools.mock_backend import MockBackend
        return MockBackend()
    if btype == "real":
        from tools.real_backend import RealBackend
        return RealBackend(settings.get("real", {}))
    raise ValueError(f"未知后端类型: {btype}")
