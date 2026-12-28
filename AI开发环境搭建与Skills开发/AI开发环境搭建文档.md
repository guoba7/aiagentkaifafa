# Claude Code + DeepSeek AI 开发环境搭建文档

> 生成日期：2026-12-28
> 代码目录：`/Users/mac/Documents/Code/aiagentkaifafa/AI开发环境搭建与Skills开发`
> 目标：① 安装 Claude Code 终端开发工具 ② 切换到 DeepSeek 模型并持久化保存 ③ 输出全部代码与指令
> 说明：章节保留原始编号（2.2、6 已移除）；2.5、2.6 的代码以链接方式打开对应源码文件。Skills 规范、源码与验证另见 [Skills开发文档.md](./Skills开发文档.md)。

---

## 0. 环境与结果总览

| 项目 | 结果 |
| --- | --- |
| 操作系统 | macOS (darwin-x64) |
| Node.js / npm | v22.23.4 / 10.9.9 |
| Claude Code | `@anthropic-ai/claude-code@2.1.358`（npm 全局安装） |
| 命令路径 | `/Users/mac/.workbuddy/binaries/node/platforms/darwin-x64/versions/22.23.4-6/bin/claude` |
| 模型切换 | 已保存至 `~/.claude/settings.json`（`env` 块，权限 `600`），Base URL 为 DeepSeek |
| DeepSeek 模型 | 当前 **V4.1 Flash**：`deepseek-flash[1m]`（DeepSeek-V4.1-Flash-1214，1M 上下文）；子代理/Haiku 用 `deepseek-flash`。可随时用 `--model v4-pro` 切至 V4 Pro |
| Key 与连通性 | 已填入真实 Key（配置脱敏保存，权限 `600`），`check-env.py` 返回 HTTP 200，Claude Code 真实对话验证通过 |

---

## 1. 安装 Claude Code（终端开发）

### 1.1 安装命令

```bash
# 前置：Node.js 18+（本机已满足 v22.23.4）
node -v
npm -v

# 官方 npm 全局安装
npm install -g @anthropic-ai/claude-code

# 验证安装
which claude
claude --version
npm list -g --depth=0
```

> **终端找不到 `claude` 时**：若 npm 全局目录位于 WorkBuddy 内置 Node 下（如 `/Users/mac/.workbuddy/binaries/node/platforms/darwin-x64/versions/22.23.4-6/bin`），该目录不在系统终端的 `PATH` 中，会报 `zsh: command not found: claude`。建一个软链到系统路径即可（Claude Code 为独立二进制，无需依赖该 Node）：
>
> ```bash
> ln -s /Users/mac/.workbuddy/binaries/node/platforms/darwin-x64/versions/22.23.4-6/bin/claude /usr/local/bin/claude
> which claude && claude --version
> ```

### 1.2 实际执行输出

```text
added 2 packages in 40s

/Users/mac/.workbuddy/binaries/node/platforms/darwin-x64/versions/22.23.4-6/bin/claude
2.1.358 (Claude Code)
├── @anthropic-ai/claude-code@2.1.358
├── @tencent/slidep@6.17.0
├── corepack@0.36.0
└── npm@10.9.9
```

---

## 2. 在终端开启 Claude Code，切换 DeepSeek 模型并保存

### 2.1 终端会话内的切换流程

```bash
cd /Users/mac/Documents/Code/aiagentkaifafa/AI开发环境搭建与Skills开发

# 启动 Claude Code 交互终端
claude
```

进入交互会话后：

| 操作 | 指令 | 说明 |
| --- | --- | --- |
| 查看/临时选择模型 | `/model` | 仅对当前会话生效，退出后丢失 |
| 查看/修改配置 | `/config` | 交互式修改配置并写入用户设置 |
| 查看当前生效配置来源 | `/status` | 确认 User / Project 设置哪一层生效 |
| 检查环境与网络 | `/doctor` | 检查 api.deepseek.com 连通性 |
| 重新加载 skills | `/reload-skills` | 新增 skill 目录后即时生效 |
| 退出会话 | `/exit` | 回到终端 |

> 由于 `/model` 只对当次会话生效，**持久化**采用 DeepSeek 官方推荐方式：把环境变量写入 `~/.claude/settings.json` 的 `env` 块，每次启动 `claude` 自动加载。

### 2.3 临时切换（仅当前终端生效）

```bash
export ANTHROPIC_BASE_URL=https://api.deepseek.com/anthropic
export ANTHROPIC_AUTH_TOKEN=<你的 DeepSeek API Key>
export ANTHROPIC_MODEL='deepseek-flash[1m]'
export ANTHROPIC_DEFAULT_OPUS_MODEL='deepseek-flash[1m]'
export ANTHROPIC_DEFAULT_SONNET_MODEL='deepseek-flash[1m]'
export ANTHROPIC_DEFAULT_HAIKU_MODEL=deepseek-flash
export CLAUDE_CODE_SUBAGENT_MODEL=deepseek-flash
export CLAUDE_CODE_EFFORT_LEVEL=max
export CLAUDE_CODE_AUTO_COMPACT_WINDOW=786432
claude
```

### 2.4 持久化保存（已执行）

**保存位置**：`~/.claude/settings.json`（用户级，所有项目生效，权限 `600`）

**脱敏模板**：[config/settings.deepseek.template.json](./config/settings.deepseek.template.json)

```json
{
  "env": {
    "ANTHROPIC_BASE_URL": "https://api.deepseek.com/anthropic",
    "ANTHROPIC_AUTH_TOKEN": "YOUR_DEEPSEEK_API_KEY",
    "ANTHROPIC_MODEL": "deepseek-flash[1m]",
    "ANTHROPIC_DEFAULT_OPUS_MODEL": "deepseek-flash[1m]",
    "ANTHROPIC_DEFAULT_SONNET_MODEL": "deepseek-flash[1m]",
    "ANTHROPIC_DEFAULT_HAIKU_MODEL": "deepseek-flash",
    "CLAUDE_CODE_SUBAGENT_MODEL": "deepseek-flash",
    "CLAUDE_CODE_EFFORT_LEVEL": "max",
    "CLAUDE_CODE_AUTO_COMPACT_WINDOW": "786432"
  }
}
```

> **重要坑点**：不要在 `settings.json` 顶层写 `"model": "deepseek-flash[1m]"`——顶层 `model` 仅接受 Claude 内置模型名，自定义模型通过 `env.ANTHROPIC_MODEL` 指定即可（`ANTHROPIC_MODEL` 优先级高于顶层 `model`）。
>
> 使用 `deepseek-flash[1m]` 这类非 Claude 模型名时，Claude Code v2.1.358 可能输出 `[claude-code:unrecognized_model] {"model":"deepseek-flash[1m]","query_source":"sdk"}` 提示；这是模型名不在内置列表中的无害告警，实测 API 请求与回复均正常（HTTP 200）。

### 2.5 一键切换脚本代码

脚本已独立存放，点击链接即可打开完整源码：

| 脚本 | 说明 | 链接 |
| --- | --- | --- |
| `switch-to-deepseek.sh` | 将 Claude Code 持久切换到 DeepSeek，支持 `--model v4.1` / `v4-pro` / `--key-only`，未传 Key 时自动沿用现有令牌 | [打开 switch-to-deepseek.sh](./scripts/switch-to-deepseek.sh) |
| `switch-to-anthropic.sh` | 从 DeepSeek 切回官方 Anthropic 端点（仅移除 DeepSeek 相关键） | [打开 switch-to-anthropic.sh](./scripts/switch-to-anthropic.sh) |
| `settings.deepseek.template.json` | 脱敏配置模板（Key 用占位符，实际写入 `~/.claude/settings.json`，权限 `600`） | [打开 settings.deepseek.template.json](./config/settings.deepseek.template.json) |

```bash
# 首次写入 Key 并选 V4.1 Flash
./scripts/switch-to-deepseek.sh --model v4.1 '<你的 DeepSeek API Key>'
# 后续切换模型无需重传 Key
./scripts/switch-to-deepseek.sh --model v4-pro
./scripts/switch-to-deepseek.sh --model v4.1
# 回退官方 Anthropic
./scripts/switch-to-anthropic.sh
```

### 2.6 环境检查脚本代码

脚本已独立存放，点击链接即可打开完整源码：

| 脚本 | 说明 | 链接 |
| --- | --- | --- |
| `check-env.py` | 校验 Claude Code 安装、DeepSeek 配置、脱敏显示 Key 并探测 API 连通性 | [打开 check-env.py](./scripts/check-env.py) |

```bash
python3 scripts/check-env.py
```

### 2.7 切换与验证的实际执行输出

```bash
chmod +x scripts/*.sh scripts/*.py
./scripts/switch-to-deepseek.sh
python3 scripts/check-env.py
claude doctor
```

```text
⚠️  未提供 DeepSeek API Key，将写入占位符 YOUR_DEEPSEEK_API_KEY
✅ 已保存 DeepSeek 配置: /Users/mac/.claude/settings.json (权限 600)
   Base URL : https://api.deepseek.com/anthropic
   Model    : deepseek-flash[1m]

== Claude Code + DeepSeek 环境检查 ==
[OK] claude: .../bin/claude (2.1.358 (Claude Code))
[OK] ANTHROPIC_BASE_URL = https://api.deepseek.com/anthropic
[OK] ANTHROPIC_MODEL = deepseek-flash[1m]
[FAIL] ANTHROPIC_AUTH_TOKEN 仍为占位符，请填入真实 DeepSeek API Key
[FAIL] DeepSeek API 可达但鉴权失败（HTTP 401），请检查 API Key
== 结论: 存在待处理项 ==

Claude Code doctor
API connectivity
- API (api.deepseek.com) via https_proxy: answered HTTP 401 in 207 ms
- ANTHROPIC_BASE_URL: set to a custom host · NODE_EXTRA_CA_CERTS: not set · CLAUDE_CODE_CLIENT_CERT: not set
No installation issues found.
```

HTTP 401 说明**网络与端点已打通、配置已被 Claude Code 正确加载**，仅差真实 API Key。

### 2.8 填入真实 Key 并验证（已完成）

```bash
DEEPSEEK_API_KEY='<你的 DeepSeek API Key>' ./scripts/switch-to-deepseek.sh --key-only
python3 scripts/check-env.py          # 期望输出 [OK] DeepSeek API 连通，HTTP 200
cd /Users/mac/Documents/Code/aiagentkaifafa/AI开发环境搭建与Skills开发
claude                                # 启动交互会话，输入 /status 查看当前模型
claude -p "请只回复一句话：你当前是否正常响应？" --output-format text   # 非交互单次验证
```

实际输出（Key 已脱敏）：

```text
== Claude Code + DeepSeek 环境检查 ==
[OK] claude: .../bin/claude (2.1.358 (Claude Code))
[OK] ANTHROPIC_BASE_URL = https://api.deepseek.com/anthropic
[OK] ANTHROPIC_MODEL = deepseek-flash[1m]
[OK] ANTHROPIC_AUTH_TOKEN = sk-bfb...9f8d
[OK] DeepSeek API 连通，HTTP 200（Key 有效）
== 结论: 全部就绪 ==

[claude-code:unrecognized_model] {"model":"deepseek-flash[1m]","query_source":"sdk"}
是的，我当前正常响应，可以正常接收你的指令并作出回复。
```

> 其中 `[claude-code:unrecognized_model]` 为自定义模型名触发的无害提示，不影响 API 调用与响应。

### 2.9 显式选择 DeepSeek V4.1（已完成）

在脚本加入 `--model` 别名后，显式执行 V4.1 选择并复验：

```bash
DEEPSEEK_API_KEY="$(python3 -c 'import json,os;print(json.load(open(os.path.expanduser("~/.claude/settings.json")))["env"]["ANTHROPIC_AUTH_TOKEN"])')" \
  ./scripts/switch-to-deepseek.sh --model v4.1
python3 scripts/check-env.py
claude -p "请只回复：模型已就绪" --output-format text
```

```text
SELECTED_MODEL=deepseek-flash[1m]
MODEL_VERSION=DeepSeek-V4.1-Flash-1214 (1M)
✅ 已保存 DeepSeek 配置: /Users/mac/.claude/settings.json (权限 600)
   Base URL : https://api.deepseek.com/anthropic
   Model    : deepseek-flash[1m]
[OK] DeepSeek API 连通，HTTP 200（Key 有效）
== 结论: 全部就绪 ==
[claude-code:unrecognized_model] {"model":"deepseek-flash[1m]","query_source":"sdk"}
模型已就绪
```

### 2.10 切回 DeepSeek V4.1 Flash（当前生效）

```bash
./scripts/switch-to-deepseek.sh --model v4.1
python3 scripts/check-env.py
claude -p "请只回复：V4.1 Flash 已就绪" --output-format text
```

```text
ℹ️  未传入 Key，将沿用现有配置中的 ANTHROPIC_AUTH_TOKEN（若无则写入占位符）
SELECTED_MODEL=deepseek-flash[1m]
MODEL_VERSION=DeepSeek-V4.1-Flash-1214 (1M)
✅ 已保存 DeepSeek 配置: /Users/mac/.claude/settings.json (权限 600)
   Base URL : https://api.deepseek.com/anthropic
   Model    : deepseek-flash[1m]
[OK] DeepSeek API 连通，HTTP 200（Key 有效）
== 结论: 全部就绪 ==
[claude-code:unrecognized_model] {"model":"deepseek-flash[1m]","query_source":"sdk"}
V4.1 Flash 已就绪
```

历史记录：此前曾执行 `./scripts/switch-to-deepseek.sh --model v4-pro` 切换至 `deepseek-v4-pro[1m]`（DeepSeek-V4-Pro-0813），`check-env.py` HTTP 200、`claude -p` 返回「V4 Pro 已就绪」。现按用户要求切回 V4.1 Flash；两个模型间切换均无需重传 Key。

---

## 3. 全流程一键复现命令清单

```bash
# 1) 安装 Claude Code
npm install -g @anthropic-ai/claude-code
claude --version

# 2) 启动终端会话（临时切换可在此用 /model，持久化需写 settings.json）
cd /Users/mac/Documents/Code/aiagentkaifafa/AI开发环境搭建与Skills开发
claude

# 3) 切换 DeepSeek V4.1 Flash 并持久化保存（首次传真实 Key；后续切模型无需重传）
./scripts/switch-to-deepseek.sh --model v4.1 '<你的 DeepSeek API Key>'
python3 scripts/check-env.py
claude doctor
claude

# 4) 回退官方 Anthropic（可选）
./scripts/switch-to-anthropic.sh
```

---

## 4. 参考资料

- DeepSeek 官方《接入 Claude Code》：<https://api-docs.deepseek.com/zh-cn/quick_start/agent_integrations/claude_code>
- DeepSeek《模型 & 价格》（V4.1-Flash-1214 模型名与版本）：<https://api-docs.deepseek.com/zh-cn/quick_start/pricing>
- DeepSeek《更新日志》（V4.1-Flash-1214 发布记录）：<https://api-docs.deepseek.com/zh-cn/updates>
- DeepSeek《使用 Anthropic API》：<https://api-docs.deepseek.com/zh-cn/guides/anthropic_api>
- Claude Code《Settings》：<https://code.claude.com/docs/en/settings>

---
