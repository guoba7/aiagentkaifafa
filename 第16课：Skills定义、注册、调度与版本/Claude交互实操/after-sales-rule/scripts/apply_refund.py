#!/usr/bin/env python3
"""退货/退款申请编排：入参校验 → 查询订单 → 规则判定 → 退款或拒绝。"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.decide import check_order  # noqa: E402


def human_result(order_id, result):
    lines = [
        "=== 退货申请判定 ===",
        f"策略版本: {result.get('policy_version', '-')}",
        f"订单号:   {order_id}",
        "",
    ]
    if result["approve"]:
        lines.append("判定结果: ✅ 通过")
        lines.append(
            f"退款结果: 成功（退款单号 {result['refund_id']}，金额 {result['refund_amount']:g}）"
        )
    else:
        lines.append("判定结果: ❌ 拒绝")
        lines.append("拒绝原因:")
        for r in result["refuse_reason"].split("；"):
            lines.append(f"  - {r}")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="退货/退款申请")
    parser.add_argument("--order-id", required=True, help="订单号，格式 ^OK-[0-9]{4}$")
    parser.add_argument("--reason", default="7天无理由", help="退货/退款原因")
    parser.add_argument("--amount", type=float, required=True, help="申请退款金额（元）")
    parser.add_argument("--policy-version", default=None, help="覆盖 current 指针，指定策略版本")
    parser.add_argument("--json", action="store_true", help="输出 JSON 格式")
    args = parser.parse_args()

    result = check_order(args.order_id, args.reason, args.amount, args.policy_version)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(human_result(args.order_id, result))


if __name__ == "__main__":
    main()
