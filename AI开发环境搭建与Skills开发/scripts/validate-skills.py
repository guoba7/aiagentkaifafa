#!/usr/bin/env python3
"""校验 Claude Code skills 目录是否符合 Agent Skills / SKILL.md 规范。"""
import os
import re
import sys

NAME_RE = re.compile(r"^[a-z0-9-]{1,64}$")
VAR_PATH_RE = re.compile(r"\$\{CLAUDE_SKILL_DIR\}/([A-Za-z0-9_./-]+)")


def parse_frontmatter(text: str):
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, "SKILL.md 必须以 --- 开头（YAML frontmatter）"
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        return None, "缺少结束的 ---"
    meta = {}
    for line in lines[1:end]:
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    return meta, None


def validate(skill_dir: str) -> list:
    issues = []
    name = os.path.basename(skill_dir.rstrip(os.sep))
    skill_md = os.path.join(skill_dir, "SKILL.md")
    if not os.path.isfile(skill_md):
        return [f"{name}: 缺少 SKILL.md"]
    with open(skill_md, encoding="utf-8") as f:
        text = f.read()
    if not NAME_RE.match(name):
        issues.append(f"{name}: 目录名不符合 [a-z0-9-]{{1,64}}")
    meta, err = parse_frontmatter(text)
    if err:
        issues.append(f"{name}: {err}")
        return issues
    fm_name = meta.get("name")
    if fm_name and fm_name != name:
        issues.append(f"{name}: frontmatter name='{fm_name}' 与目录名不一致")
    elif not fm_name:
        issues.append(f"{name}: 建议显式声明 name")
    desc = meta.get("description", "")
    if not desc or "TODO" in desc:
        issues.append(f"{name}: description 缺失或仍为 TODO")
    if len(desc) > 1024:
        issues.append(f"{name}: description 超过 1024 字符")
    if len(text.splitlines()) > 500:
        issues.append(f"{name}: SKILL.md 超过 500 行，建议拆分到 references/")
    for rel in VAR_PATH_RE.findall(text):
        if not os.path.exists(os.path.join(skill_dir, rel)):
            issues.append(f"{name}: 引用文件不存在 ${{CLAUDE_SKILL_DIR}}/{rel}")
    return issues


def main() -> int:
    root = sys.argv[1] if len(sys.argv) > 1 else ".claude/skills"
    root = os.path.abspath(root)
    if not os.path.isdir(root):
        print(f"目录不存在: {root}", file=sys.stderr)
        return 1
    dirs = sorted(
        os.path.join(root, d) for d in os.listdir(root)
        if os.path.isdir(os.path.join(root, d)) and os.path.isfile(os.path.join(root, d, "SKILL.md"))
    )
    if not dirs:
        print(f"未在 {root} 找到任何 SKILL.md")
        return 1
    all_issues = []
    for d in dirs:
        issues = validate(d)
        if issues:
            all_issues.extend(issues)
            print("❌ " + "\n   ".join(issues))
        else:
            print(f"✅ {os.path.basename(d)}: 规范校验通过")
    print(f"\n共检查 {len(dirs)} 个 skill，问题 {len(all_issues)} 项")
    return 0 if not all_issues else 1


if __name__ == "__main__":
    sys.exit(main())
