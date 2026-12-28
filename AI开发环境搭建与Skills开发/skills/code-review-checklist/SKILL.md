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
