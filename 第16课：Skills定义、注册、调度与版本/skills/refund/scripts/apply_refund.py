#!/usr/bin/env python3
"""退货/退款申请编排：查询订单 → 规则判定 → 退款或拒绝。"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.backend import get_backend
from tools.decide import decide
from tools.errors import OrderNotFoundError
from tools.policy import load_policy, read_current_version

GOODS_LABEL = {"intact": "完好", "damaged": "不完好"}


def human_result(order, result, version, refund=None):
    lines = [
        "=== 退货申请判定 ===",
        f"策略版本: {version}",
        f"订单号:   {order['order_id']}",
        f"金额:     {order['amount']:g}",
        f"下单时间: {order['order_time']}",
        f"商品状态: {GOODS_LABEL.get(order['goods_status'], order['goods_status'])}",
        "",
    ]
    if result["approved"]:
        lines.append("判定结果: ✅ 通过")
        if refund:
            lines.append(f"退款结果: 成功（退款单号 {refund['refund_id']}，金额 {refund['amount']:g}）")
    else:
        lines.append("判定结果: ❌ 拒绝")
        lines.append("拒绝原因:")
        for r in result["reasons"]:
            lines.append(f"  - {r}")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="退货/退款申请")
    parser.add_argument("--order-id", required=True, help="订单号")
    parser.add_argument("--json", action="store_true", help="输出 JSON 格式")
    args = parser.parse_args()

    backend = get_backend()
    version = read_current_version()
    policy = load_policy(version)

    try:
        order = backend.query_order(args.order_id)
    except OrderNotFoundError as e:
        print(str(e), file=sys.stderr)
        sys.exit(2)

    result = decide(order, policy)

    refund = None
    if result["approved"]:
        refund = backend.refund(order["order_id"], result["refund_amount"])

    if args.json:
        print(json.dumps(
            {"version": version, "order": order, "result": result, "refund": refund},
            ensure_ascii=False, indent=2,
        ))
    else:
        print(human_result(order, result, version, refund))


if __name__ == "__main__":
    main()
