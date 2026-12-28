#!/usr/bin/env python3
"""回滚演练（dry-run）+ 课程 6 标准用例回归统计：不修改任何状态。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.decide import decide  # noqa: E402
from tools.mock_backend import MOCK_ORDERS, sample_order  # noqa: E402
from tools.policy import (  # noqa: E402
    VERSIONS_DIR,
    list_versions,
    load_policy_doc,
    read_current_version,
    read_stable_version,
)
from tools.decide import check_order  # noqa: E402

CASES = [
    ("OK-2001", 1000, True, "5天/完好/1000"),
    ("OK-2002", 500, True, "3天/完好/500"),
    ("OK-2003", 1999, True, "6天/完好/1999"),
    ("OK-2004", 1000, False, "8天/超7天"),
    ("OK-2005", 1000, False, "商品损坏"),
    ("OK-2006", 2500, False, "金额2500超阈值"),
]


def _diff(a, b, prefix=""):
    lines = []
    for k in sorted(set(a) | set(b)):
        va, vb = a.get(k), b.get(k)
        path = f"{prefix}.{k}" if prefix else k
        if isinstance(va, dict) and isinstance(vb, dict):
            lines += _diff(va, vb, path)
        elif va != vb:
            lines.append(f"  {path}: {va!r} -> {vb!r}")
    return lines


def regression(cur):
    """跑课程 6 个标准用例，打印预期/实际并统计错误率。"""
    doc = load_policy_doc(cur)
    print(
        f"\n当前策略版本: {doc['version']} | "
        f"max_amount={doc['policy']['max_amount']} | "
        f"return_window_days={doc['policy']['return_window_days']}"
    )
    print(f"{'订单号':<10}{'场景':<20}{'预期':<8}{'实际':<8}{'结果'}")
    errors = 0
    for order_id, amount, expected, desc in CASES:
        actual = check_order(order_id, "7天无理由", amount)["approve"]
        ok = actual == expected
        errors += 0 if ok else 1
        print(
            f"{order_id:<12}{desc:<22}"
            f"{('通过' if expected else '拒绝'):<8}"
            f"{('通过' if actual else '拒绝'):<8}"
            f"{'OK' if ok else '❌ 误判'}"
        )
    rate = errors / len(CASES) * 100
    print(f"用例总数: {len(CASES)} | 错误数: {errors} | 错误率: {rate:.1f}%")
    return errors


def main():
    versions = list_versions()
    cur = read_current_version()
    stable = read_stable_version()

    if cur not in versions:
        print(f"错误: current 指向未知版本 {cur}", file=sys.stderr)
        sys.exit(1)
    if stable not in versions:
        print(f"错误: 稳定版本 {stable} 不存在", file=sys.stderr)
        sys.exit(1)

    print("=" * 44)
    print("回滚演练 (DRY-RUN) + 回归统计")
    print(f"当前版本: {cur} | 稳定版本: {stable}")
    print("=" * 44)

    cur_doc = load_policy_doc(cur)
    stable_doc = load_policy_doc(stable)

    print("\n[1] 完整性校验")
    checks = [
        ("稳定版本目录存在", os.path.isdir(os.path.join(VERSIONS_DIR, stable))),
        ("稳定版本策略可解析", isinstance(stable_doc.get("policy"), dict)),
        ("当前指针有效", cur in versions),
    ]
    ok = True
    for name, passed in checks:
        ok = ok and passed
        print(f"  {'✅' if passed else '❌'} {name}")
    if not ok:
        print("\n演练失败：完整性校验未通过，已中止（未做任何修改）。")
        sys.exit(1)

    print("\n[2] 回滚后的策略差异")
    diffs = _diff(stable_doc, cur_doc)
    for d in diffs or ["  （无差异）"]:
        print(d)

    print("\n[3] 样例订单判定对比")
    for oid in sorted(MOCK_ORDERS):
        order = sample_order(oid)
        r_cur = decide(order, cur_doc["policy"])
        r_stable = decide(order, stable_doc["policy"])
        marker = "  " if r_cur["approved"] == r_stable["approved"] else "->"
        label_cur = "通过" if r_cur["approved"] else "拒绝"
        label_stable = "通过" if r_stable["approved"] else "拒绝"
        print(f"  {marker} {oid}: 当前版={label_cur} | 稳定版={label_stable}")

    print("\n[4] 课程 6 标准用例回归（当前版本）")
    regression(cur)

    print(f"\n结论: 演练完成，current 指针未修改，仍指向 {cur}。")


if __name__ == "__main__":
    main()
