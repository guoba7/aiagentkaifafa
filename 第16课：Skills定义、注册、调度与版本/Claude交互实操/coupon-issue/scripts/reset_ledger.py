#!/usr/bin/env python3
"""重置 mock 账本：清空领取记录并恢复优惠券初始库存。"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.mock_backend import reset_ledger  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description="重置账本并恢复库存")
    parser.add_argument("--ledger", default=None, help="覆盖 mock 账本文件路径")
    parser.add_argument("--json", action="store_true", help="输出 JSON 格式")
    args = parser.parse_args()

    try:
        result = reset_ledger(args.ledger)
    except Exception as exc:  # noqa: BLE001
        print(f"重置失败：{exc}", file=sys.stderr)
        sys.exit(2)

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        stock = ", ".join(f"{k}={v}" for k, v in result["stock"].items())
        print(f"✅ 账本已重置：{result['ledger_file']}")
        print(f"领取记录已清空，库存已恢复：{stock}")


if __name__ == "__main__":
    main()
