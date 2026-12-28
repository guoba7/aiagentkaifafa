#!/usr/bin/env bash
# switch-to-deepseek.sh
# 将 Claude Code 持久切换到 DeepSeek（Anthropic 兼容端点），保存到 ~/.claude/settings.json
#
# 用法:
#   ./switch-to-deepseek.sh --model v4.1 <DEEPSEEK_API_KEY>
#   DEEPSEEK_API_KEY=sk-xxx ./switch-to-deepseek.sh --model v4.1
#   ./switch-to-deepseek.sh --key-only <DEEPSEEK_API_KEY>   # 仅更新 Key，保留模型配置
#
# 模型别名（--model）:
#   v4.1 | v4.1-flash | flash | deepseek-flash  -> DeepSeek-V4.1-Flash-1214，1M 上下文（默认）
#   v4.1-std                                   -> DeepSeek-V4.1-Flash-1214，标准上下文名
#   v4-pro | pro | deepseek-v4-pro             -> DeepSeek-V4-Pro-0813，1M 上下文
set -euo pipefail

CONFIG_DIR="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"
SETTINGS_FILE="$CONFIG_DIR/settings.json"
BASE_URL="https://api.deepseek.com/anthropic"
PLACEHOLDER="YOUR_DEEPSEEK_API_KEY"

KEY_ONLY=0
MODEL_ALIAS="v4.1"
KEY=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --model|-m) MODEL_ALIAS="${2:-}"; shift 2 ;;
    --key-only) KEY_ONLY=1; shift ;;
    -h|--help)
      sed -n '2,17p' "$0"
      exit 0 ;;
    *) KEY="$1"; shift ;;
  esac
done
KEY="${KEY:-${DEEPSEEK_API_KEY:-}}"

if [[ -z "$KEY" ]]; then
  # 未显式传 Key 时，沿用 settings.json 中已有的有效令牌，避免切换模型时误覆盖为占位符
  echo "ℹ️  未传入 Key，将沿用现有配置中的 ANTHROPIC_AUTH_TOKEN（若无则写入占位符）"
fi

python3 - "$SETTINGS_FILE" "$KEY" "$BASE_URL" "$PLACEHOLDER" "$KEY_ONLY" "$MODEL_ALIAS" <<'PY'
import json, os, sys

settings_path, key, base_url, placeholder, key_only, alias = sys.argv[1:7]
# 官方 API 只接受 deepseek-flash（V4.1-Flash-1214）与 deepseek-v4-pro（V4-Pro-0813）
# [1m] 是 DeepSeek 为 Claude Code 提供的 1M 上下文写法
MODEL_MAP = {
    "v4.1": ("deepseek-flash[1m]", "deepseek-flash", "DeepSeek-V4.1-Flash-1214 (1M)"),
    "v4.1-flash": ("deepseek-flash[1m]", "deepseek-flash", "DeepSeek-V4.1-Flash-1214 (1M)"),
    "flash": ("deepseek-flash[1m]", "deepseek-flash", "DeepSeek-V4.1-Flash-1214 (1M)"),
    "deepseek-flash": ("deepseek-flash[1m]", "deepseek-flash", "DeepSeek-V4.1-Flash-1214 (1M)"),
    "v4.1-std": ("deepseek-flash", "deepseek-flash", "DeepSeek-V4.1-Flash-1214"),
    "v4-pro": ("deepseek-v4-pro[1m]", "deepseek-v4-pro", "DeepSeek-V4-Pro-0813 (1M)"),
    "pro": ("deepseek-v4-pro[1m]", "deepseek-v4-pro", "DeepSeek-V4-Pro-0813 (1M)"),
    "deepseek-v4-pro": ("deepseek-v4-pro[1m]", "deepseek-v4-pro", "DeepSeek-V4-Pro-0813 (1M)"),
}
if alias not in MODEL_MAP:
    print(f"错误：未知模型别名 '{alias}'，可用: {', '.join(MODEL_MAP)}", file=sys.stderr)
    sys.exit(1)
primary, secondary, label = MODEL_MAP[alias]

cfg = {}
if os.path.exists(settings_path):
    try:
        with open(settings_path, encoding="utf-8") as f:
            cfg = json.load(f)
        if not isinstance(cfg, dict):
            cfg = {}
    except (ValueError, OSError) as exc:
        print(f"警告：原 settings.json 无法解析，将重建：{exc}", file=sys.stderr)

env = cfg.get("env", {})
if not isinstance(env, dict):
    env = {}

existing_token = env.get("ANTHROPIC_AUTH_TOKEN", "")
if existing_token == placeholder:
    existing_token = ""
effective_token = key or existing_token or placeholder

if key_only == "1":
    env["ANTHROPIC_AUTH_TOKEN"] = effective_token
    primary = env.get("ANTHROPIC_MODEL", "(未设置)")
else:
    env.update({
        "ANTHROPIC_BASE_URL": base_url,
        "ANTHROPIC_AUTH_TOKEN": effective_token,
        "ANTHROPIC_MODEL": primary,
        "ANTHROPIC_DEFAULT_OPUS_MODEL": primary,
        "ANTHROPIC_DEFAULT_SONNET_MODEL": primary,
        "ANTHROPIC_DEFAULT_HAIKU_MODEL": secondary,
        "CLAUDE_CODE_SUBAGENT_MODEL": secondary,
        "CLAUDE_CODE_EFFORT_LEVEL": "max",
        "CLAUDE_CODE_AUTO_COMPACT_WINDOW": "786432",
    })
    cfg.pop("model", None)  # 顶层 model 仅支持 Claude 内置模型名，自定义模型由 env.ANTHROPIC_MODEL 指定

cfg["env"] = env
os.makedirs(os.path.dirname(settings_path), exist_ok=True)
with open(settings_path, "w", encoding="utf-8") as f:
    json.dump(cfg, f, ensure_ascii=False, indent=2)
    f.write("\n")
os.chmod(settings_path, 0o600)
print(f"SELECTED_MODEL={primary}")
print(f"MODEL_VERSION={label}")
PY

echo "✅ 已保存 DeepSeek 配置: $SETTINGS_FILE (权限 600)"
echo "   Base URL : $BASE_URL"
echo "   Model    : $(python3 -c 'import json,os;print(json.load(open(os.path.join(os.environ.get("CLAUDE_CONFIG_DIR", os.path.expanduser("~/.claude")),"settings.json")))["env"].get("ANTHROPIC_MODEL",""))')"
echo "   下一步   : cd <项目目录> && claude"
