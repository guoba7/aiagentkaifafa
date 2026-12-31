"""命令行入口。

  evaluate  单一生产策略评测 + 质量门禁（CI 默认，失败非零退出）
  compare   A/B 策略对比（离线研究，不设门禁）
  gate      基于已有 results.json 重跑门禁
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src import main as pipeline
from src import gate as gate_mod
from src.config import load_config


def _emit_ci_annotation(gate):
    """GitHub Actions / 通用 CI 注解，失败时在对应文件上标注。"""
    for name, item in gate.items():
        if name == "passed" or item["pass"]:
            continue
        print(f"::error file=config/eval.yaml::指标 {name}={item['value']:.3f} 低于阈值 {item['threshold']}")


def cmd_evaluate(args):
    cfg = load_config()
    results, gate = pipeline.evaluate(cfg)
    pipeline.print_summary(results, gate)
    if not gate["passed"]:
        _emit_ci_annotation(gate)
    return 0 if gate["passed"] else 1


def cmd_compare(args):
    cfg = load_config()
    results = pipeline.compare(cfg)
    pipeline.print_comparison(results)
    return 0


def cmd_gate(args):
    cfg = load_config()
    path = args.results or os.path.join(pipeline.OUTPUT_DIR, "results.json")
    with open(path, encoding="utf-8") as f:
        results = json.load(f)
    gate = gate_mod.check(results, cfg["thresholds"])
    gate_mod.dump_gate(gate, os.path.join(pipeline.OUTPUT_DIR, "gate.json"))
    pipeline.print_summary(results, gate)
    if not gate["passed"]:
        _emit_ci_annotation(gate)
    return 0 if gate["passed"] else 1


def build_parser():
    p = argparse.ArgumentParser(prog="chunk-eval", description="分块策略评测 + CI 质量门禁")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("evaluate", help="单一生产策略评测 + 门禁").set_defaults(func=cmd_evaluate)
    sub.add_parser("compare", help="A/B 策略对比").set_defaults(func=cmd_compare)
    gp = sub.add_parser("gate", help="基于已有 results.json 重跑门禁")
    gp.add_argument("--results", help="results.json 路径（默认 data/output/results.json）")
    gp.set_defaults(func=cmd_gate)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
