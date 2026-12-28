#!/usr/bin/env bash
# switch-to-anthropic.sh
# 从 DeepSeek 切回官方 Anthropic 端点（仅移除 DeepSeek 相关键，保留其它用户设置）
set -euo pipefail

CONFIG_DIR="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"
SETTINGS_FILE="$CONFIG_DIR/settings.json"

python3 - "$SETTINGS_FILE" <<'PY'
import json, os, sys

settings_path = sys.argv[1]
if not os.path.exists(settings_path):
    print("没有找到 settings.json，无需切换。")
    sys.exit(0)
with open(settings_path, encoding="utf-8") as f:
    cfg = json.load(f)
env = cfg.get("env", {})
if isinstance(env, dict):
    for k in (
        "ANTHROPIC_BASE_URL", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_MODEL",
        "ANTHROPIC_DEFAULT_OPUS_MODEL", "ANTHROPIC_DEFAULT_SONNET_MODEL",
        "ANTHROPIC_DEFAULT_HAIKU_MODEL", "CLAUDE_CODE_SUBAGENT_MODEL",
        "CLAUDE_CODE_EFFORT_LEVEL", "CLAUDE_CODE_AUTO_COMPACT_WINDOW",
    ):
        env.pop(k, None)
    cfg["env"] = env
cfg.pop("model", None)
with open(settings_path, "w", encoding="utf-8") as f:
    json.dump(cfg, f, ensure_ascii=False, indent=2)
    f.write("\n")
os.chmod(settings_path, 0o600)
PY

echo "✅ 已切回官方 Anthropic 配置: $SETTINGS_FILE"
echo "   重新执行 claude，并完成 /login 登录即可。"
