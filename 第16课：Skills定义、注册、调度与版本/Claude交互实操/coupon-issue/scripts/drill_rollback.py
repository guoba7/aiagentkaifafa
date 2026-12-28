#!/usr/bin/env python3
"""回滚演练（dry-run，不改版本指针）+ 6 标准用例回归错误率统计。"""
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from tools.decide import check_issue  # noqa: E402
from tools.mock_backend import (  # noqa: E402
    SAMPLE_COUPONS,
    _resolve_ledger_file,
    reset_ledger,
)
from tools.policy import (  # noqa: E402
    list_versions,
    load_policy_doc,
    read_current_version,
    read_stable_version,
)

# 6 个标准回归用例：正常 3 个 + 异常 3 个
CASES = [
    {
        "id": "R-01",
        "desc": "正常：U-1001 + CP-2001 + 150 元（新用户满 100 减 20）",
        "user_id": "U-1001",
        "coupon_id": "CP-2001",
        "order_amount": 150,
        "expected": True,
    },
    {
        "id": "R-02",
        "desc": "正常：U-1002 + CP-2002 + 200 元（门槛 200 边界值）",
        "user_id": "U-1002",
        "coupon_id": "CP-2002",
        "order_amount": 200,
        "expected": True,
    },
    {
        "id": "R-03",
        "desc": "正常：U-1003 + CP-2001 + 999 元（高消费金额）",
        "user_id": "U-1003",
        "coupon_id": "CP-2001",
        "order_amount": 999,
        "expected": True,
    },
    {
        "id": "R-04",
        "desc": "异常：U-1004（历史订单 5 笔老用户）+ CP-2001 + 150 元",
        "user_id": "U-1004",
        "coupon_id": "CP-2001",
        "order_amount": 150,
        "expected": False,
    },
    {
        "id": "R-05",
        "desc": "异常：U-1001 + CP-2001 + 99 元（低于 100 门槛）",
        "user_id": "U-1001",
        "coupon_id": "CP-2001",
        "order_amount": 99,
        "expected": False,
    },
    {
        "id": "R-06",
        "desc": "异常：U-1005（已领 CP-2001）+ CP-2001 + 150 元（重复领取）",
        "user_id": "U-1005",
        "coupon_id": "CP-2001",
        "order_amount": 150,
        "expected": False,
    },
]


def _yn(value):
    return "通过" if value else "拒绝"


def regression(version, label, tmpdir):
    """在隔离临时账本上跑 6 个用例（每个用例独立账本），返回 (错误数, 错误率)。"""
    doc = load_policy_doc(version)
    policy = doc["policy"]
    print(f"\n[{label}] 策略版本 {version}")
    print(
        "策略: "
        + " | ".join(f"{k}={policy.get(k)}" for k in (
            "new_user_only",
            "max_historical_orders",
            "min_spend_required",
            "stock_check_required",
            "duplicate_claim_block",
        ))
    )
    print(f"{'用例':<8}{'场景':<52}{'预期':<8}{'实际':<8}{'结果'}")
    errors = 0
    for case in CASES:
        ledger = os.path.join(tmpdir, f"{label}-{version}-{case['id']}.json")
        result = check_issue(
            case["user_id"],
            case["coupon_id"],
            case["order_amount"],
            policy_version=version,
            ledger_file=ledger,
        )
        actual = result["approve"]
        ok = actual == case["expected"] and result.get("policy_version") == version
        errors += 0 if ok else 1
        print(
            f"{case['id']:<8}{case['desc']:<50}"
            f"{_yn(case['expected']):<8}{_yn(actual):<8}"
            f"{'OK' if ok else '❌ 误判'}"
        )
        if not ok:
            print(f"    详情: {json.dumps(result, ensure_ascii=False)}")
    total = len(CASES)
    rate = errors / total * 100
    print(f"用例总数: {total} | 错误数: {errors} | 错误率: {rate:.1f}%")
    return errors, rate


def _ledger_is_clean():
    """判断默认 data/claims.json 是否为空账本 + 初始库存。"""
    path = _resolve_ledger_file(None)
    if not os.path.isfile(path):
        return False
    try:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
    except (OSError, json.JSONDecodeError):
        return False
    base_stock = {cid: int(c["stock"]) for cid, c in SAMPLE_COUPONS.items()}
    return doc.get("claims") == [] and doc.get("stock") == base_stock


def main():
    versions = list_versions()
    cur = read_current_version()
    stable = read_stable_version()

    if cur not in versions:
        print(f"错误: current 指向未知版本 {cur}", file=sys.stderr)
        return 1
    if stable not in versions:
        print(f"错误: 稳定版本 {stable} 不存在", file=sys.stderr)
        return 1
    if "1.0.0" not in versions or "1.0.1" not in versions:
        print("错误: 需要 1.0.0 与 1.0.1 两个策略版本", file=sys.stderr)
        return 1
    if cur != "1.0.0" or stable != "1.0.0":
        print(
            f"错误: 演练要求初始 current=stable=1.0.0，当前 current={cur} stable={stable}",
            file=sys.stderr,
        )
        return 1

    print("=" * 60)
    print("回滚演练 (DRY-RUN) + 6 标准用例回归")
    print(f"当前版本: {cur} | 稳定版本: {stable} | 可用版本: {versions}")
    print("说明: 演练只读取策略并在临时账本上回归，不修改 versions 指针")
    print("=" * 60)

    print("\n[1] 完整性校验")
    checks = [
        ("稳定版本目录存在", os.path.isdir(os.path.join(ROOT, "versions", stable))),
        ("1.0.0 策略可解析", isinstance(load_policy_doc("1.0.0").get("policy"), dict)),
        ("1.0.1 故障策略可解析", isinstance(load_policy_doc("1.0.1").get("policy"), dict)),
        ("current 指针有效", cur in versions),
    ]
    for name, passed in checks:
        print(f"  {'✅' if passed else '❌'} {name}")
    if not all(p for _, p in checks):
        print("\n演练失败：完整性校验未通过，已中止（未做任何修改）。")
        return 1

    results = {}
    with tempfile.TemporaryDirectory() as tmpdir:
        print("\n[2] 1.0.0 稳定版回归")
        results["1.0.0"] = regression("1.0.0", "稳定版", tmpdir)

        print("\n[3] 1.0.1 故障版回归（duplicate_claim_block=false）")
        results["1.0.1"] = regression("1.0.1", "故障版", tmpdir)

        print(f"\n[4] 回滚后回归（模拟 current 切回 stable={stable}）")
        results["rollback"] = regression(stable, "回滚后", tmpdir)

    print("\n[5] 版本对比与错误率统计")
    labels = [
        ("1.0.0", "1.0.0 稳定版", results["1.0.0"]),
        ("1.0.1", "1.0.1 故障版", results["1.0.1"]),
        ("rollback", f"回滚后（stable={stable}）", results["rollback"]),
    ]
    for _, label, (errors, rate) in labels:
        print(f"  {label:<22} 错误数: {errors}/{len(CASES)} | 错误率: {rate:.1f}%")

    stable_errors = results["1.0.0"][0]
    faulty_errors = results["1.0.1"][0]
    rollback_errors = results["rollback"][0]
    print("\n[6] 结论")
    if stable_errors == 0 and faulty_errors > 0 and rollback_errors == 0:
        print(f"  ✅ 1.0.1 故障触发回滚条件（错误率 0.0% -> {results['1.0.1'][1]:.1f}%）")
        print(f"  ✅ 回滚到稳定版 1.0.0 后错误率恢复为 0.0%，回滚机制生效")
    else:
        print("  ⚠️ 回归结果与预期不符，请检查策略与用例")

    # 确保默认账本保持干净初始状态（演练本身只用临时账本，未写入默认账本）
    if _ledger_is_clean():
        print("\n  ✅ data/claims.json 保持干净初始状态（演练未写入默认账本）")
    else:
        reset_ledger()
        print("\n  ✅ data/claims.json 已复位为干净初始状态")

    cur_after = read_current_version()
    stable_after = read_stable_version()
    if cur_after != "1.0.0" or stable_after != "1.0.0":
        print(
            f"\n错误: 演练结束指针异常 current={cur_after} stable={stable_after}",
            file=sys.stderr,
        )
        return 1
    print(f"  ✅ 版本指针未改动: current={cur_after} | stable={stable_after}")
    print(f"  ✅ data/claims.json 路径: {_resolve_ledger_file(None)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
