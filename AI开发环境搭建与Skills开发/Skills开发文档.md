# Claude Code Skills 开发文档

> 生成日期：2026-12-28
> 代码目录：`/Users/mac/Documents/Code/aiagentkaifafa/AI开发环境搭建与Skills开发`
> 配套文档：[AI开发环境搭建文档.md](./AI开发环境搭建文档.md)（安装 Claude Code、切换 DeepSeek 模型并保存）
> 说明：本文档由原开发文档第 3 章拆出，收录 Skills 规范、3 个已开发 Skill 的源码、校验器与验证命令。

---

## 1. Skills 规范与目录

### 1.1 Claude Code Skills 规范要点

- 每个 skill 是一个目录，入口为 `SKILL.md`，**第一行必须是 `---`**，YAML frontmatter 至少含 `name`（小写字母/数字/连字符，≤64 字符，与目录名一致）与 `description`（≤1024 字符，说明做什么/何时用）。
- 正文 ≤500 行；长文档放 `references/`，模板放 `assets/`，可执行脚本放 `scripts/`，在正文中用 `${CLAUDE_SKILL_DIR}` 引用。
- 加载位置与优先级：Managed > 命令行 > 项目 `.claude/settings.local.json` > 项目 `.claude/settings.json` / `.claude/skills/` > 用户 `~/.claude/skills/`。
- 调用方式：Claude 按 `description` 自动触发，或手动输入 `/<skill-name>`；新增后执行 `/reload-skills`。
- 常用可选字段：`allowed-tools`、`disable-model-invocation: true`、`argument-hint`、`when_to_use`、`context: fork`。

### 1.2 项目目录树

```text
AI开发环境搭建与Skills开发/
├── config/
│   └── settings.deepseek.template.json     # DeepSeek 配置脱敏模板
├── scripts/
│   ├── switch-to-deepseek.sh               # 一键切换并保存 DeepSeek
│   ├── switch-to-anthropic.sh              # 一键切回官方 Anthropic
│   ├── check-env.py                        # 环境与 API 连通性检查
│   └── validate-skills.py                  # Skills 规范校验器
├── AI开发环境搭建与Skills开发文档.md  # 本文档
└── skills/
    ├── env-health-check/                   # Skill 1：环境健康检查
    │   ├── SKILL.md
    │   ├── scripts/check_env.py
    │   └── references/troubleshooting.md
    ├── skill-scaffold/                     # Skill 2：Skill 脚手架
    │   ├── SKILL.md
    │   └── scripts/scaffold_skill.py
    └── code-review-checklist/              # Skill 3：代码审查清单
        ├── SKILL.md
        └── references/checklist.md
```

同时已将 3 个 skill 以符号链接安装到个人目录（跨项目可用）：

```bash
mkdir -p ~/.claude/skills
for s in env-health-check skill-scaffold code-review-checklist; do
  ln -sfn "$PWD/skills/$s" ~/.claude/skills/$s
done
```

---

## 2. 已开发的 Skills

### 2.1 Skill 1：`env-health-check`

**[`skills/env-health-check/SKILL.md`](./skills/env-health-check/SKILL.md)**

```markdown
---
name: env-health-check
description: 检查并诊断 Claude Code 使用 DeepSeek 模型的环境配置，包括 Base URL、模型名、API Key 占位符和端点连通性。当用户询问环境是否就绪、DeepSeek 切换是否生效，或遇到 401/鉴权/proxy 错误时使用。
allowed-tools: Bash Read
---

# Claude Code + DeepSeek 环境健康检查

## 执行步骤

1. 运行检查脚本，读取 `~/.claude/settings.json` 并探测 DeepSeek Anthropic 兼容端点（不会输出 API Key 明文）：

   ```bash
   python3 ${CLAUDE_SKILL_DIR}/scripts/check_env.py
   ```

2. 若脚本返回 `HTTP 401` 或提示 Key 为占位符，引导用户执行：

   ```bash
   <项目目录>/scripts/switch-to-deepseek.sh <你的 DeepSeek API Key>
   ```

3. 若需要核对 Claude Code 当前实际加载的设置，运行 `claude doctor`，确认 `ANTHROPIC_BASE_URL` 指向 `api.deepseek.com`。

4. 根据报错查阅 `${CLAUDE_SKILL_DIR}/references/troubleshooting.md`，按对应条目给出修复命令。

## 输出要求

- 用简短清单列出：claude 版本、Base URL、模型名、Key 状态（脱敏）、API 连通性。
- 只给出可执行的最小修复命令，不粘贴或回显任何 API Key。
```

**[`skills/env-health-check/references/troubleshooting.md`](./skills/env-health-check/references/troubleshooting.md)**

```markdown
# 常见故障排查

| 现象 | 原因 | 修复 |
| --- | --- | --- |
| `HTTP 401 / Authentication Fails` | `ANTHROPIC_AUTH_TOKEN` 仍为占位符或 Key 无效 | 执行 `scripts/switch-to-deepseek.sh <真实 Key>`；Key 在 https://platform.deepseek.com/api_keys 申请 |
| `[claude-code:unrecognized_model]` | 在 settings.json 的 `model` 字段写了非 Claude 内置模型名 | 删除 `model` 字段，只保留 `env.ANTHROPIC_MODEL`，然后重启 `claude` |
| `API ... answered HTTP 403` 且 `ANTHROPIC_BASE_URL` 是 `api.anthropic.com` | 代理/网络拦截官方端点 | 若目标是 DeepSeek，检查 `~/.claude/settings.json` 的 `ANTHROPIC_BASE_URL` 是否为 `https://api.deepseek.com/anthropic` |
| 切换配置后 `claude` 仍走旧模型 | 终端里手工 `export` 的变量优先级高于 settings.json 的 `env` | `unset ANTHROPIC_BASE_URL ANTHROPIC_AUTH_TOKEN ANTHROPIC_MODEL` 后重开终端 |
| 新 Skill 未出现在 `/` 菜单 | 会话启动时目录尚不存在 | 在会话中执行 `/reload-skills`，或重启 `claude` |
| 配置不生效 | 项目级 `.claude/settings.json` 覆盖了用户级 `~/.claude/settings.json` | 运行 `claude doctor` 与 `/status` 检查生效的配置来源，统一到用户级配置 |

## 优先级备忘

`--model` > shell 中 `ANTHROPIC_MODEL` > settings.json 中的 `model` > `ANTHROPIC_DEFAULT_MODEL`。
settings 文件层级：Managed > 命令行 `--settings` > 项目 `.claude/settings.local.json` > 项目 `.claude/settings.json` > 用户 `~/.claude/settings.json`。
```

`scripts/check_env.py` 与 2.6 节脚本一致（已复制到 skill 目录，可独立运行）。

### 2.2 Skill 2：`skill-scaffold`

**[`skills/skill-scaffold/SKILL.md`](./skills/skill-scaffold/SKILL.md)**

```markdown
---
name: skill-scaffold
description: 按 Agent Skills 规范快速生成新的 Claude Code skill 目录骨架（SKILL.md、scripts/、references/），并校验目录名与 frontmatter。当用户要求新建、开发或初始化 skill 时使用。
argument-hint: <skill-name> [目标目录]
allowed-tools: Bash Read Write
---

# 生成 Skill 骨架

## 执行步骤

1. 确定 skill 名称：仅允许小写字母、数字、连字符，不超过 64 字符，且与目录名一致。
2. 运行生成脚本（`$ARGUMENTS` 为 skill 名称；默认目标目录为当前项目的 `.claude/skills`）：

   ```bash
   python3 ${CLAUDE_SKILL_DIR}/scripts/scaffold_skill.py $ARGUMENTS
   ```

   如需指定位置：

   ```bash
   python3 ${CLAUDE_SKILL_DIR}/scripts/scaffold_skill.py <skill-name> --target ~/.claude/skills
   ```

3. 编辑生成的 `SKILL.md`：补全 `description`（说明做什么 + 何时使用，≤1024 字符）和正文步骤；主文件控制在 500 行内。
4. 运行校验脚本确认规范符合：

   ```bash
   python3 <项目目录>/scripts/validate-skills.py <项目目录>/.claude/skills
   ```

5. 在 Claude Code 会话中执行 `/reload-skills` 或重启 `claude` 使新 skill 生效。

## 约定

- 脚本放在 `scripts/`，长参考文档放在 `references/`，模板放在 `assets/`，在 `SKILL.md` 中用 `${CLAUDE_SKILL_DIR}` 引用。
- 只做手动触发的工作流时，在 frontmatter 中添加 `disable-model-invocation: true`。
```

**[`skills/skill-scaffold/scripts/scaffold_skill.py`](./skills/skill-scaffold/scripts/scaffold_skill.py)**

```python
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
```

### 2.3 Skill 3：`code-review-checklist`

**[`skills/code-review-checklist/SKILL.md`](./skills/code-review-checklist/SKILL.md)**

```markdown
---
name: code-review-checklist
description: 按统一检查清单审查代码改动，输出按严重程度分级的问题列表与最小修复建议。当用户要求审查代码、review 改动、提交前检查时使用。
allowed-tools: Bash Read Grep
when_to_use: 用户提到 code review、审查改动、提交前检查、检查 diff 时
---

# 代码审查清单

## 执行步骤

1. 获取变更范围：`git status --short` 与 `git diff HEAD`，无 git 仓库时直接读取用户指定文件。
2. 按 `${CLAUDE_SKILL_DIR}/references/checklist.md` 逐项核对，只报告确有依据的问题。
3. 输出格式：
   - **阻断**：会导致错误、数据丢失或安全问题的项
   - **建议**：可维护性、性能、命名等改进
   - **通过项**：一句话带过即可
4. 每条问题给出「文件:行号 + 原因 + 最小修复代码片段」，不要重写无关代码。

## 约束

- 不臆测未看到的运行时行为；不确定时标注「需验证」。
- 不主动修改代码，除非用户明确要求修复。
```

**[`skills/code-review-checklist/references/checklist.md`](./skills/code-review-checklist/references/checklist.md)**

```markdown
# 审查检查项

## 正确性
- 边界条件：空值、空数组、越界、除零、并发竞态
- 错误处理：异常是否被吞掉、失败路径是否返回明确错误、资源是否释放
- 数据一致性：事务、幂等性、缓存与源数据同步

## 安全
- 密钥/令牌是否硬编码或写入日志、文档
- 输入校验与注入风险（SQL、命令、路径穿越）
- 权限边界与敏感信息脱敏

## 可维护性
- 命名是否表达意图，函数是否单一职责
- 重复逻辑是否可抽取，魔法数字是否有常量或注释
- 是否补充了必要的测试与文档

## 性能与兼容性
- 循环内 I/O、N+1 查询、无界内存增长
- 环境变量、依赖版本、跨平台路径兼容性
```

---

## 3. 校验器与验证输出

### 3.1 Skills 规范校验器

**`scripts/validate-skills.py`**

```python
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
```

### 3.2 开发、验证与调用输出

```bash
# 校验 3 个 skill
python3 scripts/validate-skills.py ./skills

# 用脚手架生成新 skill 并校验
python3 skills/skill-scaffold/scripts/scaffold_skill.py demo-skill --target /tmp/skill-scaffold-test
python3 scripts/validate-skills.py /tmp/skill-scaffold-test
```

```text
=== VALIDATE ===
✅ code-review-checklist: 规范校验通过
✅ env-health-check: 规范校验通过
✅ skill-scaffold: 规范校验通过

共检查 3 个 skill，问题 0 项
=== SCAFFOLD TEST ===
✅ 已生成: /tmp/skill-scaffold-test/demo-skill
   入口: /tmp/skill-scaffold-test/demo-skill/SKILL.md
   ⚠️  请编辑 SKILL.md，把 description 和执行步骤替换为真实内容
✅ demo-skill: 规范校验通过

共检查 1 个 skill，问题 0 项
```

在 Claude Code 会话中的调用方式：

```text
/env-health-check          # 手动触发环境检查
/skill-scaffold my-new-skill   # 手动触发脚手架生成
/code-review-checklist     # 手动触发代码审查
/reload-skills             # 新增 skill 后刷新
```

---

---

## 4. 快速复现与安装

```bash
cd /Users/mac/Documents/Code/aiagentkaifafa/AI开发环境搭建与Skills开发
python3 skills/skill-scaffold/scripts/scaffold_skill.py <新skill名>
python3 scripts/validate-skills.py ./skills
mkdir -p ~/.claude/skills
for s in env-health-check skill-scaffold code-review-checklist; do
  ln -sfn "$PWD/skills/$s" ~/.claude/skills/$s
done
/reload-skills             # 新增 skill 后刷新
```

## 5. 参考资料

- Claude Code《使用 skills 扩展 Claude》：<https://code.claude.com/docs/zh-CN/skills>
- Claude Code《Create custom skills》：<https://claude.com/docs/skills/how-to>
- Agent Skills 规范：<https://agentskills.io/specification>
