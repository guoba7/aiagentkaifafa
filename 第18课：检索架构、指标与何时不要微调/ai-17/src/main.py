"""入口：加载语料与问句，A/B 分块 -> BM25 检索 top-5 -> recall@5 -> 符号检验 -> 生成展示页。

流程：
  1. 语料按文档拼接（段落间用 \n 分隔），记录每个段落在拼接文本中的字符区间
  2. 对拼接文本跑分块策略，得到若干块；每个块通过与段落区间的「重叠」回映射到段落 id
  3. 问句与块做 BM25 检索取 top-5，命中任一 gold 段落即算命中
  4. 对比 A/B 的逐题命中，做符号检验
"""
import json
import os
import sys

# 让 `python3 src/main.py` 或 `python3 -m src.main` 都能找到 src 包
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.chunking import FixedSizeChunk, SentenceChunk
from src.retriever import BM25
from src import stats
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


def build_doc_text(sections):
    """把文档的段落拼成一段文本，并返回每个段落的 [start, end) 字符区间。

    先对每个段落单独 normalize 再拼接，保证区间偏移基于的是「归一化后」的文本，
    这样分块（也基于归一化文本）与 gold 段落映射才能对齐。
    """
    texts = [normalize(s["text"]) for s in sections]
    spans = []
    pos = 0
    for t in texts:
        spans.append((pos, pos + len(t)))
        pos += len(t) + 1  # 段间分隔符 "\n" 占 1 字符
    return "\n".join(texts), spans


def chunk_corpus(corpus, strategy):
    """对整份语料分块，并把每块回映射到它覆盖的段落 id。"""
    chunks = []
    for doc in corpus:
        full, spans = build_doc_text(doc["sections"])
        sec_ids = [s["id"] for s in doc["sections"]]
        for c in strategy.chunk(full):
            c.doc_id = doc["id"]
            # 区间重叠判定：块 [c.start, c.end) 与段落 [s, e) 有交集即视为覆盖该段落
            c.sections = [sid for sid, (s, e) in zip(sec_ids, spans) if s < c.end and e > c.start]
            chunks.append(c)
    return chunks


def run_strategy(corpus, questions, strategy):
    """对某一分块策略，跑完整检索评测，返回 recall@5 与逐题 top-5 详情。"""
    chunks = chunk_corpus(corpus, strategy)
    bm25 = BM25([segment(c.text) for c in chunks])
    hits = 0
    per_q = []
    for q in questions:
        qt = segment(q["text"])
        scores = bm25.score(qt)
        order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
        top5 = order[:5]
        gold = set(q["gold_sections"])
        hit = any(bool(gold & set(chunks[i].sections)) for i in top5)
        hits += int(hit)
        per_q.append({
            "id": q["id"],
            "text": q["text"],
            "gold_sections": q["gold_sections"],
            "hit": hit,
            "top5": [
                {
                    "sections": chunks[i].sections,
                    "version": chunks[i].chunk_strategy_version,
                    "score": round(scores[i], 4),
                    "snippet": chunks[i].text[:70],
                }
                for i in top5
            ],
        })
    return {
        "recall5": stats.recall5(hits, len(questions)),
        "hits": hits,
        "total": len(questions),
        "per_q": per_q,
        "chunks": chunks,
    }


def dump_json(obj, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    return path


def main():
    corpus = load_corpus()
    questions = load_questions()
    strategies = [
        ("A", "fixed", FixedSizeChunk(target_chars=45, overlap_chars=10)),
        ("B", "sentence", SentenceChunk(max_chars=45)),
    ]

    runs = {}
    for key, fname, s in strategies:
        r = run_strategy(corpus, questions, s)
        # 分块落盘，chunkStrategyVersion 随每个 chunk 写入，便于回溯
        r["dump_path"] = dump_json([c.to_dict() for c in r["chunks"]],
                                   os.path.join(OUTPUT_DIR, f"chunks_{fname}.json"))
        runs[key] = r

    a, b = runs["A"], runs["B"]
    # 逐题对比：只统计「一方命中另一方未命中」的题，作为符号检验的样本
    a_wins = b_wins = ties = 0
    for pa, pb in zip(a["per_q"], b["per_q"]):
        if pa["hit"] and not pb["hit"]:
            a_wins += 1
        elif pb["hit"] and not pa["hit"]:
            b_wins += 1
        else:
            ties += 1
    p = stats.sign_test(a_wins, b_wins, ties)
    winner_label = None
    if p < 0.05:
        if a_wins > b_wins:
            winner_label = "A · fixed 胜"
        elif b_wins > a_wins:
            winner_label = "B · sentence 胜"
    if winner_label is None:
        winner_label = "无显著差异"

    combined_questions = []
    for pa, pb in zip(a["per_q"], b["per_q"]):
        combined_questions.append({
            "id": pa["id"],
            "text": pa["text"],
            "gold_sections": pa["gold_sections"],
            "A": {"hit": pa["hit"], "top5": pa["top5"]},
            "B": {"hit": pb["hit"], "top5": pb["top5"]},
        })

    results = {
        "strategies": {
            "A": {"label": "fixed(target=45,overlap=10)", "recall5": a["recall5"], "hits": a["hits"], "total": a["total"]},
            "B": {"label": "sentence(max=45)", "recall5": b["recall5"], "hits": b["hits"], "total": b["total"]},
        },
        "comparison": {
            "a_wins": a_wins, "b_wins": b_wins, "ties": ties,
            "p": p, "winner_label": winner_label,
        },
        "questions": combined_questions,
    }

    dump_json(results, os.path.join(OUTPUT_DIR, "results.json"))
    report_path = render_report(results, os.path.join(OUTPUT_DIR, "report.html"))

    print(f"A(fixed)     recall@5 = {a['recall5']:.3f} ({a['hits']}/{a['total']})")
    print(f"B(sentence)  recall@5 = {b['recall5']:.3f} ({b['hits']}/{b['total']})")
    print(f"A 胜 {a_wins} | B 胜 {b_wins} | 平 {ties}")
    print(f"符号检验 p = {p:.4f}  结论: {winner_label}")
    print(f"结果 JSON: {os.path.join(OUTPUT_DIR, 'results.json')}")
    print(f"展示页面: {report_path}")


if __name__ == "__main__":
    main()
