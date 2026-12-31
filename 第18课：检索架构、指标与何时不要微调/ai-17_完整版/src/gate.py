"""CI 质量门禁：对指标套用阈值，产出机器可读结果供进程退出码判定。"""
import json
import os


def check(results: dict, thresholds: dict) -> dict:
    """对 results['metrics'] 里的 recall / faithfulness 套阈值，返回逐项判定。"""
    metrics = results["metrics"]
    gate = {}
    passed = True
    for name in ("recall", "faithfulness"):
        value = metrics.get(name)
        thr = thresholds.get(name)
        ok = (value >= thr) if (value is not None and thr is not None) else True
        gate[name] = {"value": round(value, 4) if value is not None else None,
                      "threshold": thr, "pass": ok}
        passed = passed and ok
    gate["passed"] = passed
    return gate


def dump_gate(gate: dict, path: str) -> str:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(gate, f, ensure_ascii=False, indent=2)
    return path
