"""语义化版本管理：查看状态、切换 current、回滚到 stable、提升 stable。"""
import argparse
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE not in sys.path:
    sys.path.insert(0, BASE)

from tools.policy import (  # noqa: E402
    list_versions,
    load_policy_doc,
    read_current_version,
    read_stable_version,
    write_current_version,
    write_stable_version,
)


def status():
    stable = read_stable_version()
    current = read_current_version()
    versions = list_versions()
    print(f"stable = {stable} | current = {current} | available = {versions}")
    for v in versions:
        doc = load_policy_doc(v)
        policy = doc.get("policy", {})
        summary = " | ".join(f"{k}={policy[k]}" for k in sorted(policy))
        print(f"  {v}: {summary} | {doc.get('notes', '')}")


def main():
    parser = argparse.ArgumentParser(description="coupon-issue 语义化版本切换与回滚")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status", help="查看 stable/current 指针与可用版本")

    sw = sub.add_parser("switch", help="切换 current 到指定版本（不改动 stable）")
    sw.add_argument("--version", required=True, help="目标版本号，如 1.0.1")

    rb = sub.add_parser("rollback", help="一键回滚 current 到 stable，或指定版本")
    rb.add_argument("--version", default=None, help="可选：回滚到指定版本")

    sub.add_parser("promote", help="将 current 指向的版本提升为 stable")

    args = parser.parse_args()

    try:
        if args.cmd == "status":
            status()
        elif args.cmd == "switch":
            before = read_current_version()
            write_current_version(args.version)
            print(
                f"切换 current: {before} -> {args.version} "
                f"(stable 仍为 {read_stable_version()})"
            )
        elif args.cmd == "rollback":
            stable = read_stable_version()
            target = args.version or stable
            before = read_current_version()
            write_current_version(target)
            print(
                f"回滚 current: {before} -> {target} "
                f"(stable={read_stable_version()})"
            )
        elif args.cmd == "promote":
            before = read_stable_version()
            target = read_current_version()
            write_stable_version(target)
            print(
                f"stable 已提升: {before} -> {target} "
                f"(current={read_current_version()})"
            )
    except (OSError, ValueError) as exc:
        print(f"❌ {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
