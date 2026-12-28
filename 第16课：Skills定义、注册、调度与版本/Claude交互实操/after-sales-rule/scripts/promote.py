#!/usr/bin/env python3
"""提升稳定版本：把指定版本（默认当前）标记为稳定版本。"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.policy import (  # noqa: E402
    list_versions,
    read_current_version,
    write_stable_version,
)


def main():
    p = argparse.ArgumentParser(description="标记稳定版本")
    p.add_argument("--version", help="要标记为稳定的版本（默认当前版本）")
    args = p.parse_args()

    versions = list_versions()
    target = args.version or read_current_version()
    if target not in versions:
        print(f"错误: 版本 {target} 不存在", file=sys.stderr)
        sys.exit(1)

    write_stable_version(target)
    print(f"已标记稳定版本: {target}")


if __name__ == "__main__":
    main()
