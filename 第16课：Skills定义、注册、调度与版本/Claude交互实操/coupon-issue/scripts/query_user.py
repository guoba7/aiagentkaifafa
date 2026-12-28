#!/usr/bin/env python3
"""查询用户工具：输出用户详情与已领取优惠券（JSON）。"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.backend import get_backend  # noqa: E402
from tools.errors import ToolPermissionError, UserNotFoundError  # noqa: E402
from tools.policy import load_skill_spec  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description="查询用户")
    parser.add_argument("--user-id", required=True, help="用户 ID，格式 ^U-[0-9]{4}$")
    parser.add_argument("--ledger", default=None, help="覆盖 mock 账本文件路径")
    args = parser.parse_args()

    try:
        backend = get_backend(load_skill_spec().get("tools", []), ledger_file=args.ledger)
        user = backend.query_user(args.user_id)
    except (UserNotFoundError, ToolPermissionError) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(2)

    print(json.dumps(user, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
