#!/usr/bin/env python3
"""优惠券发放申请编排：入参校验 → 查询用户/优惠券 → 规则判定 → 发券或拒绝。"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.decide import check_issue  # noqa: E402
from tools.errors import ToolPermissionError  # noqa: E402


def human_result(user_id, coupon_id, result):
    lines = [
        "=== 优惠券发放判定 ===",
        f"策略版本: {result.get('policy_version', '-')}",
        f"用户:     {user_id}",
        f"优惠券:   {coupon_id}",
        "",
    ]
    if result["approve"]:
        lines.append("判定结果: ✅ 通过")
        lines.append(
            "发放结果: 成功（券码 {}，优惠金额 {:g} 元）".format(
                result.get("coupon_code", "-"),
                result.get("discount_amount", 0),
            )
        )
    else:
        lines.append("判定结果: ❌ 拒绝")
        lines.append("拒绝原因:")
        for reason in result["refuse_reason"].split("；"):
            lines.append(f"  - {reason}")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="优惠券发放申请")
    parser.add_argument("--user-id", required=True, help="用户 ID，格式 ^U-[0-9]{4}$")
    parser.add_argument("--coupon-id", required=True, help="优惠券 ID，格式 ^CP-[0-9]{4}$")
    parser.add_argument("--order-amount", type=float, required=True, help="当前消费金额（元）")
    parser.add_argument(
        "--channel",
        choices=["app", "web", "mini_program"],
        default=None,
        help="领券渠道（可选：app/web/mini_program）",
    )
    parser.add_argument("--policy-version", default=None, help="覆盖 current 指针，指定策略版本")
    parser.add_argument("--ledger", default=None, help="覆盖 mock 账本文件路径")
    parser.add_argument("--json", action="store_true", help="输出 JSON 格式")
    args = parser.parse_args()

    try:
        result = check_issue(
            args.user_id,
            args.coupon_id,
            args.order_amount,
            channel=args.channel,
            policy_version=args.policy_version,
            ledger_file=args.ledger,
        )
    except (FileNotFoundError, ValueError, ToolPermissionError) as exc:
        print(f"执行失败：{exc}", file=sys.stderr)
        sys.exit(2)

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(human_result(args.user_id, args.coupon_id, result))


if __name__ == "__main__":
    main()
