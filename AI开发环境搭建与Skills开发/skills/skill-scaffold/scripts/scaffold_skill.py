#!/usr/bin/env python3
"""按 Agent Skills 规范生成 skill 目录骨架。"""
import argparse
import os
import re
import sys

NAME_RE = re.compile(r"^[a-z0-9-]{1,64}$")


def main() -> int:
    parser = argparse.ArgumentParser(description="Scaffold a Claude Code skill")
    parser.add_argument("name", help="skill 名称（小写字母/数字/连字符）")
    parser.add_argument("--target", default=".claude/skills", help="skills 根目录")
    parser.add_argument("--force", action="store_true", help="允许覆盖已有 SKILL.md")
    args = parser.parse_args()

    if not NAME_RE.match(args.name):
        print(f"错误：非法名称 '{args.name}'，仅支持小写字母、数字、连字符，长度 1-64", file=sys.stderr)
        return 1

    root = os.path.abspath(args.target)
    skill_dir = os.path.join(root, args.name)
    skill_md = os.path.join(skill_dir, "SKILL.md")
    if os.path.exists(skill_md) and not args.force:
        print(f"错误：{skill_md} 已存在（使用 --force 覆盖）", file=sys.stderr)
        return 1

    for sub in ("scripts", "references", "assets"):
        os.makedirs(os.path.join(skill_dir, sub), exist_ok=True)

    content = f"""---
name: {args.name}
description: 由 skill-scaffold 生成的自定义技能骨架，请替换本描述为具体职责与触发条件（不超过 1024 字符）。
---

# {args.name}

## 执行步骤

1. 在此补充第一步操作。
2. 在此补充第二步操作。

## 参考资源

- `scripts/`：可执行的辅助脚本，在正文中用 `${{CLAUDE_SKILL_DIR}}/scripts/<脚本名>` 引用
- `references/`：按需加载的详细文档
- `assets/`：模板与静态资源
"""
    with open(skill_md, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"✅ 已生成: {skill_dir}")
    print(f"   入口: {skill_md}")
    print("   ⚠️  请编辑 SKILL.md，把 description 和执行步骤替换为真实内容")
    return 0


if __name__ == "__main__":
    sys.exit(main())
