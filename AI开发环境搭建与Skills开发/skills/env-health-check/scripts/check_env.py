#!/usr/bin/env python3
"""检查 Claude Code + DeepSeek 环境是否就绪（不会打印 API Key 明文）。"""
import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request

SETTINGS = os.path.join(os.environ.get("CLAUDE_CONFIG_DIR", os.path.expanduser("~/.claude")), "settings.json")
PLACEHOLDER = "YOUR_DEEPSEEK_API_KEY"


def main() -> int:
    ok = True
    print("== Claude Code + DeepSeek 环境检查 ==")

    claude = shutil.which("claude")
    if claude:
        ver = subprocess.run(["claude", "--version"], capture_output=True, text=True).stdout.strip()
        print(f"[OK] claude: {claude} ({ver})")
    else:
        print("[FAIL] 未找到 claude 命令，请先安装: npm install -g @anthropic-ai/claude-code")
        ok = False

    if not os.path.exists(SETTINGS):
        print(f"[FAIL] 未找到 {SETTINGS}，请先运行 switch-to-deepseek.sh")
        return 1

    with open(SETTINGS, encoding="utf-8") as f:
        cfg = json.load(f)
    env = cfg.get("env", {})
    base = env.get("ANTHROPIC_BASE_URL", "")
    token = env.get("ANTHROPIC_AUTH_TOKEN", "")
    model = env.get("ANTHROPIC_MODEL", "")

    print(f"[{'OK' if base == 'https://api.deepseek.com/anthropic' else 'WARN'}] ANTHROPIC_BASE_URL = {base or '(未设置)'}")
    print(f"[{'OK' if model else 'WARN'}] ANTHROPIC_MODEL = {model or '(未设置)'}")
    if not token or token == PLACEHOLDER:
        print("[FAIL] ANTHROPIC_AUTH_TOKEN 仍为占位符，请填入真实 DeepSeek API Key")
        ok = False
    else:
        masked = token[:6] + "..." + token[-4:]
        print(f"[OK] ANTHROPIC_AUTH_TOKEN = {masked}")

    # 连通性与 Key 有效性探测（Anthropic Messages 兼容端点）
    if base:
        body = json.dumps({
            "model": (model or "deepseek-flash").split("[")[0],
            "max_tokens": 16,
            "messages": [{"role": "user", "content": "ping"}],
        }).encode()
        req = urllib.request.Request(
            base.rstrip("/") + "/v1/messages",
            data=body,
            headers={
                "content-type": "application/json",
                "x-api-key": token or PLACEHOLDER,
                "anthropic-version": "2023-06-01",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                print(f"[OK] DeepSeek API 连通，HTTP {resp.status}（Key 有效）")
        except urllib.error.HTTPError as e:
            if e.code == 401:
                print("[FAIL] DeepSeek API 可达但鉴权失败（HTTP 401），请检查 API Key")
                ok = False
            else:
                print(f"[WARN] DeepSeek API 返回 HTTP {e.code}: {e.read().decode(errors='replace')[:200]}")
        except Exception as e:
            print(f"[FAIL] 无法连接 DeepSeek API: {e}")
            ok = False

    print("== 结论: " + ("全部就绪" if ok else "存在待处理项") + " ==")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
