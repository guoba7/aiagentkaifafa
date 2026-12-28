"""按意图检索加载 Skills：关键词打分 + 禁用场景过滤 + Top-N 注入 + 工具白名单校验 + token 开销对比。"""
import argparse
import json
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL_DIR = BASE
if BASE not in sys.path:
    sys.path.insert(0, BASE)

from tools.backend import SYSTEM_TOOL_WHITELIST  # noqa: E402


def _load_system_whitelist():
    """从工具层读取系统白名单，保证调度器与工具层使用同一份权威白名单。"""
    return frozenset(SYSTEM_TOOL_WHITELIST)


SYSTEM_TOOL_WHITELIST = _load_system_whitelist()


def load_registry():
    with open(os.path.join(BASE, "registry", "registry.json"), encoding="utf-8") as f:
        return json.load(f)


def validate_registry(reg):
    """注册校验：工具不得超出白名单（最小权限），且必须具备适用/禁用场景。"""
    issues = []
    registry_whitelist = set(reg.get("system_tool_whitelist", []))
    if registry_whitelist != set(SYSTEM_TOOL_WHITELIST):
        issues.append(
            f"注册表白名单 {sorted(registry_whitelist)} 与系统白名单 {sorted(SYSTEM_TOOL_WHITELIST)} 不一致"
        )
    for s in reg.get("skills", []):
        illegal = sorted(set(s.get("tools", [])) - registry_whitelist - set(SYSTEM_TOOL_WHITELIST))
        if illegal:
            issues.append(f"{s['name']} 声明了白名单外工具: {illegal}")
        if not s.get("apply_when") or not s.get("forbid_when"):
            issues.append(f"{s['name']} 缺少适用场景或禁用场景")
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
                "tools": skill["tools"],
                "entry": skill["entry"],
            }
        )

    allowed = [c for c in candidates if c["status"] == "candidate"]
    allowed.sort(key=lambda c: (-c["score"], c["name"]))
    selected = allowed[: max(0, top_n)]

    injected = []
    for c in selected:
        entry_path = os.path.join(BASE, c["entry"])
        with open(entry_path, encoding="utf-8") as f:
            injected.append({"name": c["name"], "content": f.read()})

    full_corpus = ""
    for skill in reg["skills"]:
        with open(os.path.join(BASE, skill["entry"]), encoding="utf-8") as f:
            full_corpus += f.read()

    injected_text = "\n".join(x["content"] for x in injected)
    tokens_full = estimate_tokens(full_corpus)
    tokens_dispatch = estimate_tokens(injected_text)
    tools_declared = sorted({t for c in selected for t in c["tools"]})
    whitelist = sorted(reg["system_tool_whitelist"])
    tools_allowed = [t for t in tools_declared if t in whitelist]

    report = {
        "intent": intent,
        "total_registered": len(reg["skills"]),
        "candidates": candidates,
        "loaded": [c["name"] for c in selected],
        "tools_declared": tools_declared,
        "tools_whitelist_check": {
            "system_whitelist": whitelist,
            "allowed": tools_allowed,
            "rejected": sorted(set(tools_declared) - set(tools_allowed)),
            "passed": set(tools_declared) <= set(whitelist),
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
        whitelist_check = report["tools_whitelist_check"]
        verdict = "通过" if whitelist_check["passed"] else "拒绝"
        print(
            f"工具白名单校验: {whitelist_check['allowed']} "
            f"(系统白名单 {whitelist_check['system_whitelist']}) -> {verdict}"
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
    dispatch(args.intent, args.top_n, args.json)


if __name__ == "__main__":
    main()
