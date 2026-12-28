#!/usr/bin/env python3
"""回滚：把 current 指针切回稳定版本（或 --version 指定的版本）。"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.policy import (  # noqa: E402
    list_versions,
    read_current_version,
    read_stable_version,
    write_current_version,
)


def main():
    p = argparse.ArgumentParser(description="回滚到稳定版本或指定版本")
    p.add_argument("--version", help="回退到的目标版本（默认稳定版本）")
    args = p.parse_args()

    versions = list_versions()
    cur = read_current_version()
    stable = read_stable_version()
    target = args.version or stable

    if cur not in versions:
        print(f"错误: current 指向未知版本 {cur}", file=sys.stderr)
        sys.exit(1)
    if target not in versions:
        print(f"错误: 目标版本 {target} 不存在", file=sys.stderr)
        sys.exit(1)

    if cur == target:
        print(f"当前已是 {target}，无需回滚。")
        return

    write_current_version(target)
    label = "稳定版本" if target == stable else "指定版本"
    print(f"已回滚: {cur} -> {target}（{label}）")


if __name__ == "__main__":
    main()
