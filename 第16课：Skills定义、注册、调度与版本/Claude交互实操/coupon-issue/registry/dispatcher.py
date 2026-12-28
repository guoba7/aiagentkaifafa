"""按意图检索加载 Skills：关键词打分 + 禁用场景过滤 + Top-N 注入 + 工具白名单校验 + token 开销对比。"""
import argparse
import json
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE not in sys.path:
    sys.path.insert(0, BASE)

from tools.backend import SYSTEM_TOOL_WHITELIST  # noqa: E402


def load_registry():
    with open(os.path.join(BASE, "registry", "registry.json"), encoding="utf-8") as f:
        return json.load(f)


def _entry_path(entry):
    return os.path.normpath(os.path.join(BASE, entry))


def validate_registry(reg):
    """注册校验：注册表白名单与系统白名单一致；工具不得超白名单；必须有适用/禁用场景与入口文件。"""
    issues = []
    registry_whitelist = set(reg.get("system_tool_whitelist", []))
    system_whitelist = set(SYSTEM_TOOL_WHITELIST)
    if registry_whitelist != system_whitelist:
        issues.append(
            f"注册表白名单 {sorted(registry_whitelist)} 与系统白名单 "
            f"{sorted(system_whitelist)} 不一致"
        )
    for skill in reg.get("skills", []):
        name = skill.get("name", "<未命名>")
        illegal = sorted(set(skill.get("tools", [])) - system_whitelist)
        if illegal:
            issues.append(f"{name} 声明了白名单外工具: {illegal}")
        if not str(skill.get("apply_when", "")).strip() or not str(
            skill.get("forbid_when", "")
        ).strip():
            issues.append(f"{name} 缺少适用场景或禁用场景")
        entry = skill.get("entry", "")
        if not entry or not os.path.isfile(_entry_path(entry)):
            issues.append(f"{name} 入口文件不存在: {entry}")
    return issues


def score(intent, skill):
    text = intent.lower()
    hit = [k for k in skill.get("intent_keywords", []) if k.lower() in text]
    forbid = [k for k in skill.get("forbid_keywords", []) if k.lower() in text]
    return len(hit), hit, forbid


def estimate_tokens(text):
    """粗略估算 token：中文按 UTF-8 字节数 / 2.2 近似；空文本为 0。"""
    if not text.strip():
        return 0
    return max(1, round(len(text.encode("utf-8")) / 2.2))


def dispatch(intent, top_n=1, as_json=False):
    reg = load_registry()
    issues = validate_registry(reg)
    if issues:
        raise RuntimeError("注册表校验失败: " + "; ".join(issues))

    candidates = []
    for skill in reg["skills"]:
        n, hit, forbid = score(intent, skill)
        if n == 0 and not forbid:
            continue
        status = "blocked" if forbid else "candidate"
        candidates.append(
            {
                "name": skill["name"],
                "score": n,
                "matched_keywords": hit,
                "forbid_hits": forbid,
                "status": status,
                "tools": skill.get("tools", []),
                "entry": skill["entry"],
            }
        )

    allowed = [c for c in candidates if c["status"] == "candidate"]
    allowed.sort(key=lambda c: (-c["score"], c["name"]))
    selected = allowed[: max(0, top_n)]

    injected = []
    for c in selected:
        with open(_entry_path(c["entry"]), encoding="utf-8") as f:
            injected.append({"name": c["name"], "content": f.read()})

    full_corpus = ""
    for skill in reg["skills"]:
        with open(_entry_path(skill["entry"]), encoding="utf-8") as f:
            full_corpus += f.read()

    injected_text = "\n".join(x["content"] for x in injected)
    tokens_full = estimate_tokens(full_corpus)
    tokens_dispatch = estimate_tokens(injected_text)

    # 工具白名单以 tools/backend.py 的 SYSTEM_TOOL_WHITELIST 为权威来源
    system_whitelist = sorted(SYSTEM_TOOL_WHITELIST)
    tools_declared = sorted({t for c in selected for t in c.get("tools", [])})
    tools_allowed = [t for t in tools_declared if t in SYSTEM_TOOL_WHITELIST]
    tools_rejected = sorted(set(tools_declared) - set(tools_allowed))

    report = {
        "intent": intent,
        "total_registered": len(reg["skills"]),
        "candidates": candidates,
        "loaded": [c["name"] for c in selected],
        "tools_declared": tools_declared,
        "tools_whitelist_check": {
            "system_whitelist": system_whitelist,
            "allowed": tools_allowed,
            "rejected": tools_rejected,
            "passed": not tools_rejected,
        },
        "tokens_full_load": tokens_full,
        "tokens_dispatch_load": tokens_dispatch,
        "saved_ratio": round(1 - tokens_dispatch / tokens_full, 3) if tokens_full else 0.0,
        "injected_skill_context": injected,
    }

    if as_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"意图: {intent}")
        print(
            f"已注册技能: {report['total_registered']} | 命中候选: {len(candidates)} | "
            f"实际加载(Top-{top_n}): {report['loaded'] or '无'}"
        )
        for c in candidates:
            tag = "拦截(禁用场景)" if c["status"] == "blocked" else "放行"
            print(
                f"  - {c['name']}: score={c['score']} 命中={c['matched_keywords']} "
                f"禁用命中={c['forbid_hits']} -> {tag}"
            )
        wc = report["tools_whitelist_check"]
        verdict = "通过" if wc["passed"] else "拒绝"
        print(
            f"工具白名单校验: {wc['allowed']} "
            f"(系统白名单 {wc['system_whitelist']}) -> {verdict}"
        )
        print(
            f"上下文开销: 全量加载≈{tokens_full} tokens / 按意图加载≈{tokens_dispatch} tokens "
            f"(节省 {report['saved_ratio'] * 100:.1f}%)"
        )
    return report


def main():
    parser = argparse.ArgumentParser(description="按意图检索调度 Skills（Top-N 注入）")
    parser.add_argument("--intent", required=True, help="用户请求文本")
    parser.add_argument("--top-n", type=int, default=1, help="最多加载的 Skill 数量")
    parser.add_argument("--json", action="store_true", help="以 JSON 格式输出")
    args = parser.parse_args()
    try:
        dispatch(args.intent, args.top_n, args.json)
    except RuntimeError as exc:
        print(f"调度失败：{exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
