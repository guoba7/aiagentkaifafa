"""语义化版本管理：查看状态、切换 current、回滚到 stable、提升 stable。"""
import argparse
import json
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VER_DIR = os.path.join(BASE, "versions")
CURRENT = os.path.join(VER_DIR, "current")
STABLE = os.path.join(VER_DIR, "stable")


def available_versions():
    return sorted(
        d
        for d in os.listdir(VER_DIR)
        if os.path.isfile(os.path.join(VER_DIR, d, "policy.json"))
    )


def read_pointer(path):
    with open(path, encoding="utf-8") as f:
        return f.read().strip()


def write_pointer(path, version):
    if version not in available_versions():
        raise ValueError(
            f"版本不存在: {version}（可用版本: {available_versions()}）"
        )
    with open(path, "w", encoding="utf-8") as f:
        f.write(version + "\n")


def status():
    stable = read_pointer(STABLE)
    current = read_pointer(CURRENT)
    versions = available_versions()
    print(f"stable = {stable} | current = {current} | available = {versions}")
    for v in versions:
        with open(os.path.join(VER_DIR, v, "policy.json"), encoding="utf-8") as f:
            doc = json.load(f)
        print(f"  {v}: max_amount={doc['policy']['max_amount']} | {doc['notes']}")


def main():
    parser = argparse.ArgumentParser(description="after-sales-rule 语义化版本切换与回滚")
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
            before = read_pointer(CURRENT)
            write_pointer(CURRENT, args.version)
            print(
                f"切换 current: {before} -> {args.version} "
                f"(stable 仍为 {read_pointer(STABLE)})"
            )
        elif args.cmd == "rollback":
            stable = read_pointer(STABLE)
            target = args.version or stable
            before = read_pointer(CURRENT)
            write_pointer(CURRENT, target)
            print(
                f"回滚 current: {before} -> {target} "
                f"(stable={read_pointer(STABLE)})"
            )
        elif args.cmd == "promote":
            before = read_pointer(STABLE)
            target = read_pointer(CURRENT)
            write_pointer(STABLE, target)
            print(f"stable 已提升: {before} -> {target} (current={read_pointer(CURRENT)})")
    except (OSError, ValueError) as exc:
        print(f"❌ {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
