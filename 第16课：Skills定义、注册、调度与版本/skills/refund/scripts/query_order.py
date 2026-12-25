#!/usr/bin/env python3
"""查询订单工具：输出订单详情（JSON）。"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.backend import get_backend
from tools.errors import OrderNotFoundError


def main():
    p = argparse.ArgumentParser(description="查询订单")
    p.add_argument("--order-id", required=True, help="订单号")
    args = p.parse_args()

    try:
        order = get_backend().query_order(args.order_id)
    except OrderNotFoundError as e:
        print(str(e), file=sys.stderr)
        sys.exit(2)

    print(json.dumps(order, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
