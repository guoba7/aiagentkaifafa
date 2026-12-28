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
