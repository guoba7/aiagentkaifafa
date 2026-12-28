#!/usr/bin/env python3
"""查询优惠券工具：输出优惠券门槛、优惠金额与当前库存（JSON）。"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.backend import get_backend  # noqa: E402
from tools.errors import CouponNotFoundError, IssueError, ToolPermissionError  # noqa: E402
from tools.policy import load_skill_spec  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description="查询优惠券")
    parser.add_argument("--coupon-id", required=True, help="优惠券 ID，格式 ^CP-[0-9]{4}$")
    parser.add_argument("--ledger", default=None, help="覆盖 mock 账本文件路径")
    args = parser.parse_args()

    try:
        backend = get_backend(load_skill_spec().get("tools", []), ledger_file=args.ledger)
        coupon = backend.query_coupon(args.coupon_id)
    except (CouponNotFoundError, IssueError, ToolPermissionError) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(2)

    print(json.dumps(coupon, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
