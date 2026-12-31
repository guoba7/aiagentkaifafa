"""加载评测配置（config/eval.yaml），缺省时回退内置默认值，保证无配置也能跑。"""
import copy
import os

try:
    import yaml
    _HAS_YAML = True
except ImportError:  # 无 pyyaml 时退回默认值，脚本仍可运行
    yaml = None
    _HAS_YAML = False

_CONFIG_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "config", "eval.yaml",
)

DEFAULTS = {
    "thresholds": {"recall": 0.80, "faithfulness": 0.75},
    "retrieval": {"top_k": 5},
    "faithfulness": {"tau": 0.5},
    "production": {"strategy": {"type": "sentence", "max_chars": 80}},
    "strategies": {
        "A": {"type": "fixed", "target_chars": 45, "overlap_chars": 10},
        "B": {"type": "sentence", "max_chars": 45},
    },
}


def _deep_merge(base, override):
    out = copy.deepcopy(base)
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def load_config(path=None):
    cfg = copy.deepcopy(DEFAULTS)
    p = path or _CONFIG_PATH
    if _HAS_YAML and os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            loaded = yaml.safe_load(f)
        if loaded:
            cfg = _deep_merge(cfg, loaded)
    return cfg
