#!/usr/bin/env python3
"""退款工具：对指定订单发起退款（直接调用，不做规则判定）。"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.backend import get_backend  # noqa: E402
from tools.policy import load_skill_spec  # noqa: E402


def main():
    p = argparse.ArgumentParser(description="退款")
    p.add_argument("--order-id", required=True, help="订单号")
    p.add_argument("--amount", type=float, required=True, help="退款金额")
    args = p.parse_args()

    result = get_backend(load_skill_spec().get("tools", [])).refund(args.order_id, args.amount)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
