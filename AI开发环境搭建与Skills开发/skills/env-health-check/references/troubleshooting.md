# 常见故障排查

| 现象 | 原因 | 修复 |
| --- | --- | --- |
| `HTTP 401 / Authentication Fails` | `ANTHROPIC_AUTH_TOKEN` 仍为占位符或 Key 无效 | 执行 `scripts/switch-to-deepseek.sh <真实 Key>`；Key 在 https://platform.deepseek.com/api_keys 申请 |
| `[claude-code:unrecognized_model]` | 使用了 `deepseek-flash[1m]` 等非 Claude 内置模型名 | 无害告警，不影响请求；若只想消除提示，可在 `env.ANTHROPIC_MODEL` 改用 `deepseek-flash`。同时不要在顶层 `model` 写自定义模型名 |
| `HTTP 400 / supported API model names are deepseek-flash, deepseek-v4-pro` | 配置了 `deepseek-v4.1` 等不存在的字面模型名 | V4.1 的 API 名是 `deepseek-flash`（当前版本 V4.1-Flash-1214）；Claude Code 用 `deepseek-flash[1m]` 启用 1M 上下文。执行 `./scripts/switch-to-deepseek.sh --model v4.1` |
| `API ... answered HTTP 403` 且 `ANTHROPIC_BASE_URL` 是 `api.anthropic.com` | 代理/网络拦截官方端点 | 若目标是 DeepSeek，检查 `~/.claude/settings.json` 的 `ANTHROPIC_BASE_URL` 是否为 `https://api.deepseek.com/anthropic` |
| 切换配置后 `claude` 仍走旧模型 | 终端里手工 `export` 的变量优先级高于 settings.json 的 `env` | `unset ANTHROPIC_BASE_URL ANTHROPIC_AUTH_TOKEN ANTHROPIC_MODEL` 后重开终端 |
| 新 Skill 未出现在 `/` 菜单 | 会话启动时目录尚不存在 | 在会话中执行 `/reload-skills`，或重启 `claude` |
| 配置不生效 | 项目级 `.claude/settings.json` 覆盖了用户级 `~/.claude/settings.json` | 运行 `claude doctor` 与 `/status` 检查生效的配置来源，统一到用户级配置 |

## 优先级备忘

`--model` > shell 中 `ANTHROPIC_MODEL` > settings.json 中的 `model` > `ANTHROPIC_DEFAULT_MODEL`。
settings 文件层级：Managed > 命令行 `--settings` > 项目 `.claude/settings.local.json` > 项目 `.claude/settings.json` > 用户 `~/.claude/settings.json`。
