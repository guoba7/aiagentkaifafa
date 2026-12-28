# Claude Code + DeepSeek AI 开发环境搭建与 Skills 开发

本目录收录终端 AI 开发环境搭建的全部文档、脚本与 Skills 代码，配套站点首页「环境搭建」模块。

## 文档

- [AI开发环境搭建文档.md](./AI开发环境搭建文档.md)：安装 Claude Code、切换 DeepSeek V4.1 Flash 并保存的全部指令、配置与脚本说明。
- [Skills开发文档.md](./Skills开发文档.md)：Skills 规范、3 个已开发 Skill 的完整源码、校验器与验证命令。

## 配置与脚本

| 文件 | 用途 |
| --- | --- |
| [config/settings.deepseek.template.json](./config/settings.deepseek.template.json) | 脱敏配置模板（写入 `~/.claude/settings.json`，权限 `600`） |
| [scripts/switch-to-deepseek.sh](./scripts/switch-to-deepseek.sh) | 一键切换 DeepSeek 并保存；支持 `--model v4.1` / `v4-pro` / `--key-only`，自动沿用现有 Key |
| [scripts/switch-to-anthropic.sh](./scripts/switch-to-anthropic.sh) | 切回官方 Anthropic 端点 |
| [scripts/check-env.py](./scripts/check-env.py) | 环境检查与 API 连通性验证（Key 脱敏显示） |
| [scripts/validate-skills.py](./scripts/validate-skills.py) | Skills 规范校验器 |

## Skills

| Skill | 入口 | 说明 |
| --- | --- | --- |
| `env-health-check` | [SKILL.md](./skills/env-health-check/SKILL.md) | 环境健康检查与故障排查 |
| `skill-scaffold` | [SKILL.md](./skills/skill-scaffold/SKILL.md) | 生成符合 Agent Skills 规范的骨架 |
| `code-review-checklist` | [SKILL.md](./skills/code-review-checklist/SKILL.md) | 代码审查清单与分级输出模板 |

## 快速使用

```bash
cd "AI开发环境搭建与Skills开发"
./scripts/switch-to-deepseek.sh --model v4.1 '<你的 DeepSeek API Key>'
python3 scripts/check-env.py
python3 scripts/validate-skills.py ./skills
claude
```

> 注意：模板与文档均不包含真实 API Key；真实令牌仅保存在本机 `~/.claude/settings.json`（权限 `600`）。
