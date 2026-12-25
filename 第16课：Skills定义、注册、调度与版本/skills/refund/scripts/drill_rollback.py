#!/usr/bin/env python3
"""回滚演练（dry-run）：模拟回滚到稳定版本，校验一致性并对比行为，不修改任何状态。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.decide import decide
from tools.mock_backend import SAMPLE_ORDERS
from tools.policy import (
    VERSIONS_DIR,
    list_versions,
    load_policy_doc,
    read_current_version,
    read_stable_version,
)


def _diff(a, b, prefix=""):
    lines = []
    keys = sorted(set(a) | set(b))
    for k in keys:
        va, vb = a.get(k), b.get(k)
        path = f"{prefix}.{k}" if prefix else k
        if isinstance(va, dict) and isinstance(vb, dict):
            lines += _diff(va, vb, path)
        elif va != vb:
            lines.append(f"  {path}: {va!r} -> {vb!r}")
    return lines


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

    if cur == stable:
        print(f"当前已是稳定版本 {stable}，无回滚演练目标。")
        return

    cur_doc = load_policy_doc(cur)
    stable_doc = load_policy_doc(stable)

    print("=" * 44)
    print("回滚演练 (DRY-RUN)")
    print(f"目标: {cur} -> {stable}（稳定版本）")
    print("=" * 44)

    # 1. 完整性校验
    checks = [
        ("稳定版本目录存在", os.path.isdir(os.path.join(VERSIONS_DIR, stable))),
        ("稳定版本策略可解析", isinstance(stable_doc.get("policy"), dict)),
        ("当前指针有效", cur in versions),
    ]
    print("\n[1] 完整性校验")
    ok = True
    for name, passed in checks:
        ok = ok and passed
        print(f"  {'✅' if passed else '❌'} {name}")
    if not ok:
        print("\n演练失败：完整性校验未通过，已中止（未做任何修改）。")
        sys.exit(1)

    # 2. 回滚后的策略差异
    print("\n[2] 回滚后的策略差异")
    diffs = _diff(stable_doc, cur_doc)
    if diffs:
        for d in diffs:
            print(d)
    else:
        print("  （无差异）")

    # 3. 行为对比（用样例订单跑两版策略）
    print("\n[3] 样例订单判定对比")
    for oid in sorted(SAMPLE_ORDERS):
        order = SAMPLE_ORDERS[oid]
        r_cur = decide(order, cur_doc["policy"])
        r_stable = decide(order, stable_doc["policy"])
        marker = "  " if r_cur["approved"] == r_stable["approved"] else "->"
        label_cur = "通过" if r_cur["approved"] else "拒绝"
        label_stable = "通过" if r_stable["approved"] else "拒绝"
        print(f"  {marker} {oid}: 当前版={label_cur} | 稳定版={label_stable}")

    print(f"\n结论: 演练通过，回滚可行。本次为 dry-run，current 指针未修改，仍指向 {cur}。")


if __name__ == "__main__":
    main()
