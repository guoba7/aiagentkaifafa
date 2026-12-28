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
