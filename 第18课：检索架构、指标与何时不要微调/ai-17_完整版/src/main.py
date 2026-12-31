"""评测流水线：分块 -> BM25 检索 top-k -> 召回@k + 忠实度 -> 门禁 / A/B 对比。

默认 evaluate 跑单一生产策略（蓝绿迁移后锁定的唯一上线策略）并套阈值门禁；
compare 保留 A/B 对比供离线研究，不设门禁。
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.chunking import FixedSizeChunk, SentenceChunk
from src.retriever import BM25
from src import stats
from src import metrics
from src import gate as gate_mod
from src.report import render as render_report
from src.tokenizer import normalize, segment

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
OUTPUT_DIR = os.path.join(DATA_DIR, "output")


def load_corpus():
    with open(os.path.join(DATA_DIR, "corpus.json"), encoding="utf-8") as f:
        return json.load(f)["documents"]


def load_questions():
    with open(os.path.join(DATA_DIR, "questions.json"), encoding="utf-8") as f:
        return json.load(f)["questions"]


def build_section_lookup(corpus):
    """section id -> 原文，用于忠实度里取 gold 参考答案。"""
    return {s["id"]: s["text"] for d in corpus for s in d["sections"]}


def build_strategy(spec):
    t = spec["type"]
    if t == "fixed":
        return FixedSizeChunk(target_chars=spec.get("target_chars", 45),
                              overlap_chars=spec.get("overlap_chars", 10))
    if t == "sentence":
        return SentenceChunk(max_chars=spec.get("max_chars", 45))
    raise ValueError(f"未知策略类型: {t}")


def build_doc_text(sections):
    texts = [normalize(s["text"]) for s in sections]
    spans = []
    pos = 0
    for t in texts:
        spans.append((pos, pos + len(t)))
        pos += len(t) + 1  # 段间分隔符 "\n"
    return "\n".join(texts), spans


def chunk_corpus(corpus, strategy):
    chunks = []
    for doc in corpus:
        full, spans = build_doc_text(doc["sections"])
        sec_ids = [s["id"] for s in doc["sections"]]
        for c in strategy.chunk(full):
            c.doc_id = doc["id"]
            c.sections = [sid for sid, (s, e) in zip(sec_ids, spans) if s < c.end and e > c.start]
            chunks.append(c)
    return chunks


def run_strategy(corpus, questions, section_lookup, strategy, top_k=5, tau=0.5):
    chunks = chunk_corpus(corpus, strategy)
    bm25 = BM25([segment(c.text) for c in chunks])
    hits = 0
    faith_sum = 0.0
    faith_n = 0
    per_q = []
    for q in questions:
        qt = segment(q["text"])
        scores = bm25.score(qt)
        order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
        topk = order[:top_k]
        gold = set(q["gold_sections"])
        hit = any(bool(gold & set(chunks[i].sections)) for i in topk)
        hits += int(hit)

        gold_text = "\n".join(
            normalize(section_lookup[sid]) for sid in q["gold_sections"] if sid in section_lookup
        )
        ctx_texts = [chunks[i].text for i in topk]
        f = metrics.faithfulness(gold_text, ctx_texts, tau=tau)
        faith_sum += f
        faith_n += 1

        per_q.append({
            "id": q["id"],
            "text": q["text"],
            "gold_sections": q["gold_sections"],
            "hit": hit,
            "faithfulness": round(f, 4),
            "top5": [
                {
                    "sections": chunks[i].sections,
                    "version": chunks[i].chunk_strategy_version,
                    "score": round(scores[i], 4),
                    "snippet": chunks[i].text[:70],
                }
                for i in topk
            ],
        })

    return {
        "recall": stats.recall5(hits, len(questions)),
        "hits": hits,
        "total": len(questions),
        "faithfulness": faith_sum / faith_n if faith_n else 0.0,
        "per_q": per_q,
        "chunks": chunks,
    }


def dump_json(obj, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    return path


def strategy_label(strategy) -> str:
    return f"{strategy.name}({strategy.signature()})"


def evaluate(cfg):
    """单一生产策略评测 + 门禁。返回 (results, gate)。"""
    corpus = load_corpus()
    questions = load_questions()
    section_lookup = build_section_lookup(corpus)
    top_k = cfg["retrieval"]["top_k"]
    tau = cfg["faithfulness"]["tau"]
    strategy = build_strategy(cfg["production"]["strategy"])

    r = run_strategy(corpus, questions, section_lookup, strategy, top_k=top_k, tau=tau)
    dump_json([c.to_dict() for c in r["chunks"]],
              os.path.join(OUTPUT_DIR, "chunks_prod.json"))

    results = {
        "strategy": {"label": strategy_label(strategy)},
        "metrics": {
            "recall": r["recall"],
            "faithfulness": r["faithfulness"],
            "hits": r["hits"],
            "total": r["total"],
        },
        "thresholds": cfg["thresholds"],
        "questions": r["per_q"],
    }
    gate = gate_mod.check(results, cfg["thresholds"])
    results["gate"] = gate

    dump_json(results, os.path.join(OUTPUT_DIR, "results.json"))
    gate_mod.dump_gate(gate, os.path.join(OUTPUT_DIR, "gate.json"))
    render_report(results, os.path.join(OUTPUT_DIR, "report.html"))
    return results, gate


def compare(cfg):
    """A/B 策略对比（离线研究）。返回 results。"""
    corpus = load_corpus()
    questions = load_questions()
    section_lookup = build_section_lookup(corpus)
    top_k = cfg["retrieval"]["top_k"]
    tau = cfg["faithfulness"]["tau"]

    runs = {}
    for key, spec in cfg["strategies"].items():
        runs[key] = run_strategy(corpus, questions, section_lookup,
                                 build_strategy(spec), top_k=top_k, tau=tau)
        dump_json([c.to_dict() for c in runs[key]["chunks"]],
                  os.path.join(OUTPUT_DIR, f"chunks_{key.lower()}.json"))

    a, b = runs["A"], runs["B"]
    a_wins = b_wins = ties = 0
    for pa, pb in zip(a["per_q"], b["per_q"]):
        if pa["hit"] and not pb["hit"]:
            a_wins += 1
        elif pb["hit"] and not pa["hit"]:
            b_wins += 1
        else:
            ties += 1
    p = stats.sign_test(a_wins, b_wins, ties)
    if p < 0.05:
        winner_label = "A · fixed 胜" if a_wins > b_wins else "B · sentence 胜"
    else:
        winner_label = "无显著差异"

    combined = []
    for pa, pb in zip(a["per_q"], b["per_q"]):
        combined.append({
            "id": pa["id"], "text": pa["text"], "gold_sections": pa["gold_sections"],
            "A": {"hit": pa["hit"], "faithfulness": pa["faithfulness"], "top5": pa["top5"]},
            "B": {"hit": pb["hit"], "faithfulness": pb["faithfulness"], "top5": pb["top5"]},
        })

    results = {
        "strategies": {
            "A": {"label": strategy_label(build_strategy(cfg["strategies"]["A"])),
                  "recall": a["recall"], "faithfulness": a["faithfulness"],
                  "hits": a["hits"], "total": a["total"]},
            "B": {"label": strategy_label(build_strategy(cfg["strategies"]["B"])),
                  "recall": b["recall"], "faithfulness": b["faithfulness"],
                  "hits": b["hits"], "total": b["total"]},
        },
        "comparison": {"a_wins": a_wins, "b_wins": b_wins, "ties": ties,
                       "p": p, "winner_label": winner_label},
        "questions": combined,
    }
    dump_json(results, os.path.join(OUTPUT_DIR, "comparison.json"))
    render_report(results, os.path.join(OUTPUT_DIR, "report.html"))
    return results


def print_summary(results, gate):
    m = results["metrics"]
    print(f"生产策略: {results['strategy']['label']}")
    print(f"  召回  recall@5    = {m['recall']:.3f} ({m['hits']}/{m['total']})")
    print(f"  忠实度 faithfulness = {m['faithfulness']:.3f}")
    for name, item in gate.items():
        if name == "passed":
            continue
        mark = "PASS" if item["pass"] else "FAIL"
        print(f"  门禁 {name}: {item['value']:.3f} >= {item['threshold']}  [{mark}]")
    print(f"  总判定: {'PASS' if gate['passed'] else 'FAIL'}")


def print_comparison(results):
    s = results["strategies"]
    c = results["comparison"]
    print(f"A({s['A']['label']}) recall@5={s['A']['recall']:.3f} 忠实度={s['A']['faithfulness']:.3f}")
    print(f"B({s['B']['label']}) recall@5={s['B']['recall']:.3f} 忠实度={s['B']['faithfulness']:.3f}")
    print(f"A 胜 {c['a_wins']} | B 胜 {c['b_wins']} | 平 {c['ties']}")
    print(f"符号检验 p = {c['p']:.4f}  结论: {c['winner_label']}")
    print(f"对比 JSON: {os.path.join(OUTPUT_DIR, 'comparison.json')}")


if __name__ == "__main__":
    from src.config import load_config
    results, gate = evaluate(load_config())
    print_summary(results, gate)
    sys.exit(0 if gate["passed"] else 1)
