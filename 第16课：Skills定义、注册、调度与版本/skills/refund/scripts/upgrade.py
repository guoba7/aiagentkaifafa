#!/usr/bin/env python3
"""升级策略：以当前版本为基创建 vN+1，可选调整阈值，并切换 current 指针。"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import yaml

from tools.policy import (
    VERSIONS_DIR,
    list_versions,
    load_policy_doc,
    policy_path,
    read_current_version,
    read_stable_version,
    write_current_version,
)


def next_version():
    nums = [int(v.lstrip("v")) for v in list_versions()]
    return f"v{max(nums) + 1}"


def main():
    p = argparse.ArgumentParser(description="升级退款策略")
    p.add_argument("--days", type=int, help="新的无理由天数")
    p.add_argument("--min", type=int, dest="min_amount", help="新的金额下限")
    p.add_argument("--max", type=int, dest="max_amount", help="新的金额上限")
    p.add_argument("--note", default="", help="版本说明")
    args = p.parse_args()

    cur = read_current_version()
    new = next_version()
    doc = load_policy_doc(cur)
    doc["version"] = new

    changed = []
    if args.days is not None:
        doc["policy"]["return_window_days"] = args.days
        changed.append(f"无理由天数 -> {args.days}")
    if args.min_amount is not None:
        doc["policy"]["min_amount"] = args.min_amount
        changed.append(f"金额下限 -> {args.min_amount}")
    if args.max_amount is not None:
        doc["policy"]["max_amount"] = args.max_amount
        changed.append(f"金额上限 -> {args.max_amount}")
    if args.note:
        doc["notes"] = args.note

    os.makedirs(os.path.join(VERSIONS_DIR, new), exist_ok=True)
    with open(policy_path(new), "w", encoding="utf-8") as f:
        yaml.safe_dump(doc, f, allow_unicode=True, sort_keys=False)

    write_current_version(new)

    print(f"已升级: {cur} -> {new}")
    if changed:
        print("变更项:")
        for c in changed:
            print(f"  - {c}")
    print(f"当前策略: {doc['policy']}")
    print(f"稳定版本仍为: {read_stable_version()}（验证新版本无误后可 promote 提升）")


if __name__ == "__main__":
    main()
