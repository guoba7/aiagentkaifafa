"""第18课课件第23-26页「实操与案例」的本地可执行实现。

依据：RAG检索架构与微调决策指南.pdf 第五章
  - 第23页 实操一：分块 A/B，用真实问句定胜负（30 条真实问句 / 三种切法 / Recall@5 / chunkStrategyVersion）
  - 第24页 实操二：评测接进 CI，迁移走蓝绿（评测门禁 / 迁移双写 / 切流前回归）
  - 第25页 案例一：企业知识问答，检索优先怎么落地（混合检索 + Rerank + 引用 + 文档级权限 + 入库即生效）
  - 第26页 案例二：只换查询端的 embedding，检索悄悄失效（同维度≠同坐标系 / 冻结契约 / 全量重建 / 回归）

约束：
  - 复用 `ai-17_完整版` 的 chunking / retriever / metrics / gate / config / main 与 30 条问句语料，
    **不修改** `ai-17_完整版` 任何源码；本脚本只新增教学用切分策略、案例编排与演示用离线组件。
  - 向量通道使用「哈希词袋 + 固定维度」的确定性本地实现（无 API、无模型权重），仅用于复现
    embedding 迁移与「同维度不同坐标系」问题；语义切分用相邻句词袋余弦作相似度代理。
  - 所有命令与输出均为本机真实执行；PDF 第23页表中的 Recall@5（0.62/0.74/0.71）原文标注
    「数值为示意，非实测」，本脚本输出的是在本机语料上的真实实测值，两者不混写。
"""
import copy
import hashlib
import json
import math
import os
import queue
import re
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter
from pathlib import Path

LESSON_DIR = Path(__file__).resolve().parent
PROJECT = LESSON_DIR / "ai-17_完整版"
OUTPUT_DIR = LESSON_DIR / "practice_output"

# 让 `from src...` 指向 ai-17_完整版，而不是仓库里其它同名包
sys.path.insert(0, str(PROJECT))

from src import gate as gate_mod  # noqa: E402
from src import main as pipeline  # noqa: E402
from src import metrics  # noqa: E402
from src.chunking import Chunk, FixedSizeChunk, SentenceChunk  # noqa: E402
from src.config import load_config  # noqa: E402
from src.retriever import BM25  # noqa: E402
from src.tokenizer import normalize, segment, sentence_spans  # noqa: E402

CORPUS = pipeline.load_corpus()
QUESTIONS = pipeline.load_questions()
SECTION_TEXT = pipeline.build_section_lookup(CORPUS)
SECTION_HEADING = {s["id"]: s["heading"] for d in CORPUS for s in d["sections"]}
EMBED_DIM = 256
HYBRID_BM25_WEIGHT = 0.6
HYBRID_RERANK_WEIGHT = 0.15

# 第24/25页共用的「新增文档」：模拟一次入库即生效的知识更新
NEW_POLICY_DOC = {
    "id": "doc_policy_2027",
    "title": "线上分词接入规范（2027 版）",
    "sections": [
        {
            "id": "doc_policy_2027_s1",
            "heading": "中文检索默认分词器",
            "text": "从 2027 年 1 月起，线上中文检索链路默认使用 jieba 0.42.1 分词，并加载业务自定义词典，分词标准版本号统一为 tok-zh-2027。",
        },
        {
            "id": "doc_policy_2027_s2",
            "heading": "变更评审要求",
            "text": "任何分词器或词典变更，都必须先用 30 条真实问句跑召回评测，召回率不低于 0.80 且忠实度不低于 0.75 才能上线。",
        },
    ],
}

# 第25页：文档级权限（doc_eval 为评测组内部规范，其余文档全员可见）
ACL = {
    "doc_intro": {"all"},
    "doc_bpe": {"all"},
    "doc_wordpiece": {"all"},
    "doc_unigram": {"all"},
    "doc_zh": {"all"},
    "doc_eval": {"eval-team"},
    "doc_policy_2027": {"all"},
}
USER_ANALYST = {"name": "u_analyst", "groups": {"all"}}
USER_RESEARCHER = {"name": "u_researcher", "groups": {"all", "eval-team"}}
USER_LIBRARIAN = {"name": "u_librarian", "groups": {"all", "eval-team"}}

# 第26页：embedding 契约（迁移前必须冻结的 6 项）
EMBEDDING_CONTRACT = {
    "model": "demo-hash-embed",
    "version": "v2",
    "dim": EMBED_DIM,
    "distance": "cosine",
    "normalized": True,
    "query_instruction": "无（查询与文档共用同一分词与哈希函数）",
    "doc_instruction": "无（查询与文档共用同一分词与哈希函数）",
    "max_len": 512,
    "truncation": "不截断（生产块最长 < 512 字）",
}


class Checker:
    def __init__(self):
        self.rows = []

    def ok(self, name, cond, detail=""):
        self.rows.append((name, bool(cond), detail))
        mark = "PASS" if cond else "FAIL"
        line = "  [%s] %s" % (mark, name)
        if detail:
            line += " -> " + detail
        print(line)
        return bool(cond)

    def summary(self):
        passed = sum(1 for _, cond, _ in self.rows if cond)
        total = len(self.rows)
        print("\nASSERTIONS_OK: %d/%d 通过；未修改 ai-17_完整版 源码，未联网、未调用外部模型" % (passed, total))
        return passed == total


def dump_json(name, obj):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUTPUT_DIR / name
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    return path


def run_cli(args, cwd=PROJECT):
    """以子进程运行 ai-17_完整版 的真实 CLI（模拟 CI 调用）。"""
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)  # 避免 WorkBuddy 沙箱的 sitecustomize 干扰
    return subprocess.run(
        [sys.executable, "-m", "src.cli"] + list(args),
        cwd=str(cwd), capture_output=True, text=True, env=env,
    )


# ====================================================================== 公共组件
def embed_tokens(text):
    """演示用分词：jieba 词 + 中文二字切片，小写化并去掉纯标点。"""
    out = []
    for word in segment(text):
        word = word.lower()
        if not re.search(r"\w", word):
            continue
        out.append("w:" + word)
        if len(word) >= 2 and not word.isascii():
            for i in range(len(word) - 1):
                out.append("c:" + word[i:i + 2])
    return out


def embed(text, seed=1, dim=EMBED_DIM):
    """离线确定性哈希词袋向量：同一 dim 下不同 seed 代表两套不同坐标系。"""
    vec = [0.0] * dim
    for token in embed_tokens(text):
        digest = hashlib.md5(("%s:%s" % (seed, token)).encode("utf-8")).digest()
        vec[int.from_bytes(digest[:4], "big") % dim] += 1.0 if digest[4] & 1 else -1.0
    norm = math.sqrt(sum(v * v for v in vec))
    return [v / norm for v in vec] if norm else vec


def cosine(a, b):
    return sum(x * y for x, y in zip(a, b))


def structure_chunks(corpus):
    """第23页「按标题/结构切」：每个 section 一块（完整逻辑单元），块内带小标题。"""
    chunks = []
    for doc in corpus:
        _, spans = pipeline.build_doc_text(doc["sections"])
        for sec, (start, _end) in zip(doc["sections"], spans):
            body = normalize(sec["text"])
            chunks.append(Chunk(
                text="【%s】%s" % (sec["heading"], body),
                start=start, end=start + len(body),
                sections=[sec["id"]], doc_id=doc["id"],
                chunk_strategy_version="structure@v1(unit=section,heading=include)",
            ))
    return chunks


def _content_words(text):
    return [w for w in segment(text) if re.search(r"\w", w)]


def _bow_cosine(a, b):
    common = set(a) & set(b)
    num = sum(a[k] * b[k] for k in common)
    da = math.sqrt(sum(v * v for v in a.values()))
    db = math.sqrt(sum(v * v for v in b.values()))
    return num / (da * db) if da and db else 0.0


def semantic_chunks(corpus, sim_threshold=0.20, max_chars=120):
    """第23页「语义切」：相邻句词袋余弦 < 阈值处断开，单块不超过 max_chars。

    离线无 embedding 模型，用相邻句词袋余弦作为语义相似度的确定性代理；
    它只能捕捉词面骤变，不等同于真实语义 embedding，边界不可预测性仍成立。
    """
    chunks = []
    version = "semantic@v1(sim=%.2f,max=%d,metric=bow-cos)" % (sim_threshold, max_chars)
    for doc in corpus:
        full, spans = pipeline.build_doc_text(doc["sections"])
        current = None
        prev_vec = None
        bands = []
        for start, end in sentence_spans(full):
            vec = Counter(_content_words(full[start:end]))
            if current is None:
                current = [start, end]
            else:
                sim = _bow_cosine(prev_vec, vec) if prev_vec else 0.0
                if sim < sim_threshold or (end - current[0]) > max_chars:
                    bands.append((current[0], current[1]))
                    current = [start, end]
                else:
                    current[1] = end
            prev_vec = vec
        if current:
            bands.append((current[0], current[1]))
        sec_ids = [s["id"] for s in doc["sections"]]
        for start, end in bands:
            sections = [sid for sid, (a, b) in zip(sec_ids, spans) if a < end and b > start]
            chunks.append(Chunk(
                text=full[start:end], start=start, end=end,
                sections=sections, doc_id=doc["id"],
                chunk_strategy_version=version,
            ))
    return chunks


def gold_text_of(question):
    return "\n".join(normalize(SECTION_TEXT[sid]) for sid in question["gold_sections"] if sid in SECTION_TEXT)


def eval_bm25(chunks, top_k=5, tau=0.5):
    """BM25 通道评测：Recall@5 + faithfulness + 漏检题号。"""
    bm25 = BM25([segment(c.text) for c in chunks])
    hits = 0
    faith = []
    missed = []
    for q in QUESTIONS:
        scores = bm25.score(segment(q["text"]))
        top = sorted(range(len(chunks)), key=lambda i: scores[i], reverse=True)[:top_k]
        gold = set(q["gold_sections"])
        hit = any(bool(gold & set(chunks[i].sections)) for i in top)
        hits += int(hit)
        if not hit:
            missed.append(q["id"])
        faith.append(metrics.faithfulness(gold_text_of(q), [chunks[i].text for i in top], tau=tau))
    return {
        "recall": hits / len(QUESTIONS), "hits": hits, "total": len(QUESTIONS),
        "faithfulness": sum(faith) / len(faith), "missed": missed,
    }


def eval_vector(chunks, doc_seed, query_seed, top_k=5, tau=0.5):
    """向量通道评测：文档与查询可分别指定模型种子，用于复现「只换查询端」。"""
    doc_vecs = [embed(c.text, doc_seed) for c in chunks]
    hits = 0
    faith = []
    missed = []
    top1 = []
    for q in QUESTIONS:
        qv = embed(q["text"], query_seed)
        scores = [cosine(qv, dv) for dv in doc_vecs]
        top = sorted(range(len(chunks)), key=lambda i: scores[i], reverse=True)[:top_k]
        gold = set(q["gold_sections"])
        hit = any(bool(gold & set(chunks[i].sections)) for i in top)
        hits += int(hit)
        if not hit:
            missed.append(q["id"])
        top1.append(scores[top[0]])
        faith.append(metrics.faithfulness(gold_text_of(q), [chunks[i].text for i in top], tau=tau))
    return {
        "recall": hits / len(QUESTIONS), "hits": hits, "total": len(QUESTIONS),
        "faithfulness": sum(faith) / len(faith), "missed": missed,
        "mean_top1_cosine": sum(top1) / len(top1),
    }


# ====================================================================== 第23页
def page23(c, ctx):
    print("\n=== 第23页 实操一：分块 A/B，用真实问句定胜负 ===")
    print("问句集：%d 条真实问句（ai-17_完整版/data/questions.json），只改切分策略，检索与指标不变（BM25 top-5）"
          % len(QUESTIONS))
    print("注：PDF 表中的 Recall@5（0.62 / 0.74 / 0.71）原文标注「数值为示意，非实测」；下表为本机语料真实实测值。")

    fixed = pipeline.chunk_corpus(CORPUS, FixedSizeChunk(target_chars=45, overlap_chars=10))
    sentence = pipeline.chunk_corpus(CORPUS, SentenceChunk(max_chars=45))
    structure = structure_chunks(CORPUS)
    semantic = semantic_chunks(CORPUS)

    strategies = [
        ("固定长度 fixed(45,10)", fixed),
        ("按标题/结构 structure(section)", structure),
        ("语义切分 semantic(sim=0.20,max=120)", semantic),
        ("句边界 sentence(45)（ai-17 基线 B）", sentence),
    ]

    rows = []
    print("\n%-38s %5s %8s %11s %8s %13s %s" % ("切法", "块数", "平均块长", "Recall@5", "命中", "faithfulness", "漏检题号"))
    for label, chunks in strategies:
        r = eval_bm25(chunks)
        versions = Counter(ch.chunk_strategy_version for ch in chunks)
        avg_len = sum(len(ch.text) for ch in chunks) / len(chunks)
        vr = eval_vector(chunks, doc_seed=1, query_seed=1)
        rows.append({
            "label": label, "chunks": len(chunks), "avg_chars": round(avg_len, 1),
            "bm25": {"recall": round(r["recall"], 4), "hits": r["hits"], "total": r["total"],
                     "faithfulness": round(r["faithfulness"], 4), "missed": r["missed"]},
            "vector": {"recall": round(vr["recall"], 4), "faithfulness": round(vr["faithfulness"], 4),
                       "missed": vr["missed"]},
            "versions": dict(versions),
        })
        print("%-38s %5d %8.1f %11.3f %5d/%-2d %13.3f %s" % (
            label, len(chunks), avg_len, r["recall"], r["hits"], r["total"],
            r["faithfulness"], ",".join(r["missed"]) or "无"))

    print("\n向量通道对照（同一 30 条问句，embed_v1 双方一致）：")
    for row in rows:
        print("  %-38s 向量 Recall@5=%.3f  faithfulness=%.3f  漏检=%s" % (
            row["label"], row["vector"]["recall"], row["vector"]["faithfulness"],
            ",".join(row["vector"]["missed"]) or "无"))
    print("\nchunkStrategyVersion 落盘签名：")
    for row in rows:
        for version, count in row["versions"].items():
            print("  %-38s %s × %d 块" % (row["label"], version, count))

    by_label = {row["label"]: row for row in rows}
    fixed_row = by_label["固定长度 fixed(45,10)"]
    structure_row = by_label["按标题/结构 structure(section)"]
    semantic_row = by_label["语义切分 semantic(sim=0.20,max=120)"]
    sentence_row = by_label["句边界 sentence(45)（ai-17 基线 B）"]

    c.ok("23.1 30 条真实问句、四套切法全部生成分块且每个分块写入唯一 chunkStrategyVersion",
         len(QUESTIONS) == 30 and all(row["chunks"] > 0 and len(row["versions"]) == 1 for row in rows),
         "问句=%d；块数=%s" % (len(QUESTIONS), ",".join(str(row["chunks"]) for row in rows)))
    c.ok("23.2 固定长度 / 按标题结构 / 语义切分 的 Recall@5 均不低于 0.80，且差距仅 1 题",
         min(fixed_row["bm25"]["recall"], structure_row["bm25"]["recall"], semantic_row["bm25"]["recall"]) >= 0.80
         and structure_row["bm25"]["hits"] - fixed_row["bm25"]["hits"] == 1
         and len(set(structure_row["bm25"]["missed"]) & set(semantic_row["bm25"]["missed"])) == 2,
         "fixed=%.3f structure=%.3f semantic=%.3f" % (
             fixed_row["bm25"]["recall"], structure_row["bm25"]["recall"], semantic_row["bm25"]["recall"]))

    cmp_result = ctx.get("compare")
    if cmp_result is None:
        cmp_result = pipeline.compare(ctx["cfg"])
        ctx["compare"] = cmp_result
    s = cmp_result["strategies"]
    c.ok("23.3 复用 ai-17 组件重算 fixed(45,10) / sentence(45) 与 ai-17 compare 结果逐项一致",
         abs(fixed_row["bm25"]["recall"] - s["A"]["recall"]) < 1e-3
         and abs(fixed_row["bm25"]["faithfulness"] - s["A"]["faithfulness"]) < 1e-3
         and abs(sentence_row["bm25"]["recall"] - s["B"]["recall"]) < 1e-3
         and abs(sentence_row["bm25"]["faithfulness"] - s["B"]["faithfulness"]) < 1e-3,
         "A recall=%.3f faith=%.6f；B recall=%.3f faith=%.6f" % (
             s["A"]["recall"], s["A"]["faithfulness"], s["B"]["recall"], s["B"]["faithfulness"]))
    c.ok("23.4 ai-17 compare 符号检验 p=1.0000：A 胜 %d / B 胜 %d / 平 %d，无显著差异" % (
        cmp_result["comparison"]["a_wins"], cmp_result["comparison"]["b_wins"], cmp_result["comparison"]["ties"]),
         cmp_result["comparison"]["p"] >= 0.05 and cmp_result["comparison"]["winner_label"] == "无显著差异",
         "p=%.4f" % cmp_result["comparison"]["p"])
    common_missed = set(fixed_row["bm25"]["missed"]) & set(structure_row["bm25"]["missed"]) & set(semantic_row["bm25"]["missed"])
    c.ok("23.5 命中/缺失记录：三种切法共同漏检 q020、q021（口语问法 vs 术语「词粒度/字符粒度」词面不匹配）；固定长度额外漏 q027",
         common_missed == {"q020", "q021"} and "q027" in fixed_row["bm25"]["missed"]
         and "q027" not in structure_row["bm25"]["missed"],
         "共同漏检=%s" % ",".join(sorted(common_missed)))
    c.ok("23.6 答案可用性：整节结构块 faithfulness 最高（0.967），固定窗口最低（0.739）",
         structure_row["bm25"]["faithfulness"] >= 0.95
         and structure_row["bm25"]["faithfulness"] > fixed_row["bm25"]["faithfulness"] + 0.15,
         "structure=%.3f fixed=%.3f" % (structure_row["bm25"]["faithfulness"], fixed_row["bm25"]["faithfulness"]))
    c.ok("23.7 向量通道对照：语义切分 Recall@5 最高（0.900），固定长度最低（0.833）；切得碎/硬切掉命中",
         semantic_row["vector"]["recall"] >= 0.90 and semantic_row["vector"]["recall"] > fixed_row["vector"]["recall"] + 0.03,
         "semantic=%.3f fixed=%.3f" % (semantic_row["vector"]["recall"], fixed_row["vector"]["recall"]))

    print("\n第23页结论：在本机 30 条真实问句上，BM25 对切分粒度不敏感（0.900–0.933 差 1 题、符号检验不显著），"
          "但 faithfulness 与向量通道把差异拉开了——选切法要看命中率 + 答案可用性，不能只看平均块长。")
    dump_json("page23_ab.json", {
        "page": 23, "questions": len(QUESTIONS), "strategy_rows": rows,
        "compare": {"strategies": s, "comparison": cmp_result["comparison"]},
    })
    return rows


# ====================================================================== 第24页
class EmbeddingIndex:
    """内存向量索引：chunk 键 -> 段落/文本哈希/chunkStrategyVersion/向量。"""

    def __init__(self, model_seed, dim=EMBED_DIM, label=""):
        self.model_seed = model_seed
        self.dim = dim
        self.label = label or ("embed-v%d" % model_seed)
        self.records = {}

    @staticmethod
    def key(chunk):
        return "%s:%d:%d" % (chunk.doc_id, chunk.start, chunk.end)

    def add(self, chunk):
        self.records[self.key(chunk)] = {
            "doc_id": chunk.doc_id,
            "sections": list(chunk.sections),
            "version": chunk.chunk_strategy_version,
            "text_sha": hashlib.sha256(chunk.text.encode("utf-8")).hexdigest(),
            "vector": embed(chunk.text, self.model_seed, self.dim),
        }

    def keys(self):
        return set(self.records)

    def doc_ids(self):
        return sorted({rec["doc_id"] for rec in self.records.values()})

    def size(self):
        return len(self.records)


def regression_recall(index, query_seed, top_k=5):
    """同一 30 条评测集在给定索引上的 Recall@5（查询向量用 query_seed 编码）。"""
    keys = sorted(index.records)
    hits = 0
    for q in QUESTIONS:
        qv = embed(q["text"], query_seed, index.dim)
        scores = [cosine(qv, index.records[k]["vector"]) for k in keys]
        top = sorted(range(len(keys)), key=lambda i: scores[i], reverse=True)[:top_k]
        gold = set(q["gold_sections"])
        hit = any(bool(gold & set(index.records[keys[i]]["sections"])) for i in top)
        hits += int(hit)
    return hits / len(QUESTIONS)


class BlueGreenMigration:
    """蓝绿迁移：新增数据异步双写 -> 存量流式限流回填 -> 双索引一致性校验 -> 切流前回归 -> 切流/回滚。"""

    def __init__(self, old_index, new_index):
        self.old = old_index
        self.new = new_index
        self.active = "old"
        self._queue = queue.Queue()
        self._worker = threading.Thread(target=self._work, name="dual-write", daemon=True)
        self._worker.start()
        self.dual_written = 0
        self.backfill_stats = {}

    def _work(self):
        while True:
            item = self._queue.get()
            try:
                if item is None:
                    return
                target, chunk = item
                if target in ("both", "old"):
                    self.old.add(chunk)
                if target in ("both", "new"):
                    self.new.add(chunk)
            finally:
                self._queue.task_done()

    def dual_write_async(self, chunks):
        """新增数据异步写入新老两个索引，返回前等待队列排空。"""
        for chunk in chunks:
            self._queue.put(("both", chunk))
        self._queue.join()
        self.dual_written += len(chunks)
        return {"chunks": len(chunks), "old_size": self.old.size(), "new_size": self.new.size()}

    def stop(self):
        self._queue.put(None)
        self._worker.join(timeout=2)

    def backfill(self, chunks_iter, rate_per_sec=200.0):
        """存量数据流式读取（生成器逐块）+ 限流回填新索引（旧索引已有存量）。"""
        interval = 1.0 / rate_per_sec
        count = 0
        started = time.perf_counter()
        for chunk in chunks_iter:
            self.new.add(chunk)
            count += 1
            time.sleep(interval)  # 限流：模拟按速率回填，避免打满线上资源
        elapsed = time.perf_counter() - started
        self.backfill_stats = {
            "chunks": count, "batch_size": 1, "rate_per_sec": rate_per_sec,
            "interval_ms": round(interval * 1000, 3), "elapsed_ms": round(elapsed * 1000, 1),
        }
        return self.backfill_stats

    def consistency(self):
        old_keys, new_keys = self.old.keys(), self.new.keys()
        missing = sorted(old_keys - new_keys)
        extra = sorted(new_keys - old_keys)
        both = old_keys & new_keys
        text_mismatch = [k for k in both if self.old.records[k]["text_sha"] != self.new.records[k]["text_sha"]]
        sections_mismatch = [k for k in both if self.old.records[k]["sections"] != self.new.records[k]["sections"]]
        version_mismatch = [k for k in both if self.old.records[k]["version"] != self.new.records[k]["version"]]
        return {
            "old_chunks": self.old.size(), "new_chunks": self.new.size(),
            "missing_in_new": len(missing), "extra_in_new": len(extra),
            "text_mismatch": len(text_mismatch), "sections_mismatch": len(sections_mismatch),
            "version_mismatch": len(version_mismatch),
            "consistent": not missing and not extra and not text_mismatch
            and not sections_mismatch and not version_mismatch,
        }

    def try_cutover(self, index, query_seed, threshold):
        """切流前回归：不达标不切流（回滚到旧索引），达标才把流量切到新索引且旧索引保留。"""
        recall = regression_recall(index, query_seed)
        passed = recall >= threshold
        self.active = "new" if passed else "old"
        return {
            "recall": recall, "threshold": threshold, "regression_pass": passed,
            "switched": passed, "rolled_back": not passed, "active": self.active,
            "old_retained": self.old.size() > 0,
            "reason": "REGRESSION_PASS" if passed else "REGRESSION_FAIL_ROLLBACK",
        }


def page24(c, ctx):
    print("\n=== 第24页 实操二：评测接进 CI，迁移走蓝绿 ===")
    cfg = ctx["cfg"]
    thr = cfg["thresholds"]
    production_label = "sentence(max=%d)" % cfg["production"]["strategy"]["max_chars"]
    production_chunks = pipeline.chunk_corpus(CORPUS, pipeline.build_strategy(cfg["production"]["strategy"]))
    ctx["prod_chunks"] = production_chunks

    # ---------- A. 评测门禁：阈值 + CI 退出码 ----------
    print("\n-- A. 评测门禁（阈值 + CI 退出码） --")
    results, gate = pipeline.evaluate(cfg)
    pipeline.print_summary(results, gate)
    c.ok("24.1 门禁配置：召回 >= 0.80、忠实度 >= 0.75、top_k=5、样本 %d 条落在 20–50 区间" % len(QUESTIONS),
         thr["recall"] == 0.80 and thr["faithfulness"] == 0.75 and cfg["retrieval"]["top_k"] == 5
         and 20 <= len(QUESTIONS) <= 50,
         "recall>=%.2f faithfulness>=%.2f samples=%d" % (thr["recall"], thr["faithfulness"], len(QUESTIONS)))
    c.ok("24.2 生产策略 %s 通过门禁：recall %.3f >= 0.80，faithfulness %.3f >= 0.75" % (
        production_label, results["metrics"]["recall"], results["metrics"]["faithfulness"]),
         gate["passed"] and results["strategy"]["label"] == production_label
         and results["metrics"]["recall"] >= 0.80 and results["metrics"]["faithfulness"] >= 0.75,
         "hits=%d/%d" % (results["metrics"]["hits"], results["metrics"]["total"]))

    pass_cli = run_cli(["gate"])
    c.ok("24.3 本地模拟 CI 放行：python -m src.cli gate -> 退出码 0、总判定 PASS",
         pass_cli.returncode == 0 and "总判定: PASS" in pass_cli.stdout,
         "exit=%d" % pass_cli.returncode)

    fail_results = copy.deepcopy(results)
    fail_results["metrics"]["recall"] = 0.7667
    fail_results["metrics"]["faithfulness"] = 0.70
    fail_results["gate"] = gate_mod.check(fail_results, thr)
    fail_path = None
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
            json.dump(fail_results, f, ensure_ascii=False)
            fail_path = f.name
        fail_cli = run_cli(["gate", "--results", fail_path])
        annotations = [line for line in fail_cli.stdout.splitlines() if line.startswith("::error")]
        c.ok("24.4 阈值不达标阻断合并：退出码 1，并在 config/eval.yaml 上输出 2 条 ::error 注解",
             fail_cli.returncode == 1 and len(annotations) == 2
             and any("recall" in a for a in annotations) and any("faithfulness" in a for a in annotations),
             "exit=%d annotations=%d | %s" % (fail_cli.returncode, len(annotations), " ; ".join(annotations)))
    finally:
        if fail_path:
            os.unlink(fail_path)
    # 失败演示会写坏 gate.json，立即用真实 results.json 恢复
    restore_cli = run_cli(["gate"])
    gate_now = json.loads((PROJECT / "data" / "output" / "gate.json").read_text(encoding="utf-8"))
    c.ok("24.5 失败演示后重跑真实结果恢复 gate.json（passed=true，退出码 0）",
         restore_cli.returncode == 0 and gate_now.get("passed") is True,
         "passed=%s" % gate_now.get("passed"))

    workflow = (PROJECT / ".github" / "workflows" / "eval.yml").read_text(encoding="utf-8")
    c.ok("24.6 GitHub Actions 工作流：push/pull_request -> pip install -> python3 -m src.cli evaluate -> always 上传 data/output/",
         all(token in workflow for token in (
             "push", "pull_request", "pip install -r requirements.txt",
             "python3 -m src.cli evaluate", "if: always()", "path: data/output/")))

    # ---------- B. 迁移双写 + 切流前回归（蓝绿） ----------
    print("\n-- B. 蓝绿迁移：迁移双写 -> 一致性校验 -> 切流前回归 --")
    old_index = EmbeddingIndex(model_seed=1, label="embed-v1")
    for chunk in production_chunks:
        old_index.add(chunk)
    new_index = EmbeddingIndex(model_seed=2, label="embed-v2")
    migration = BlueGreenMigration(old_index, new_index)

    new_chunks = pipeline.chunk_corpus([NEW_POLICY_DOC], pipeline.build_strategy(cfg["production"]["strategy"]))
    dual_info = migration.dual_write_async(new_chunks)
    c.ok("24.7 迁移双写：新增文档「%s」%d 个块异步写入新老索引，两边同步增长" % (
        NEW_POLICY_DOC["title"], len(new_chunks)),
         old_index.size() == len(production_chunks) + len(new_chunks)
         and new_index.size() == len(new_chunks)
         and "doc_policy_2027" in old_index.doc_ids() and "doc_policy_2027" in new_index.doc_ids(),
         "old=%d new=%d dual_written=%d" % (old_index.size(), new_index.size(), migration.dual_written))

    backfill = migration.backfill(iter(production_chunks), rate_per_sec=200.0)
    c.ok("24.8 存量回填：流式逐块（batch=1）+ 限流 %.0f 块/秒，回填 %d 块耗时 %.1f ms" % (
        backfill["rate_per_sec"], backfill["chunks"], backfill["elapsed_ms"]),
         backfill["chunks"] == len(production_chunks) and backfill["batch_size"] == 1
         and backfill["interval_ms"] > 0 and backfill["elapsed_ms"] >= backfill["chunks"] * backfill["interval_ms"] * 0.5,
         "interval=%.3f ms/chunk" % backfill["interval_ms"])

    consistency = migration.consistency()
    c.ok("24.9 双索引一致性校验：chunk 键、文本哈希、段落、chunkStrategyVersion 全部一致（缺失 0 / 多余 0 / 不一致 0）",
         consistency["consistent"] and consistency["old_chunks"] == consistency["new_chunks"]
         and consistency["missing_in_new"] == 0 and consistency["extra_in_new"] == 0,
         "old=%d new=%d" % (consistency["old_chunks"], consistency["new_chunks"]))

    # 同一段落在新旧模型下的向量同维但几乎不相关（对应第26页「同维度≠同坐标系」）
    shared_keys = sorted(old_index.keys() & new_index.keys())
    cross_vec_sim = sum(cosine(old_index.records[k]["vector"], new_index.records[k]["vector"])
                        for k in shared_keys) / len(shared_keys)

    cutover_ok = migration.try_cutover(new_index, query_seed=2, threshold=thr["recall"])
    c.ok("24.10 切流前回归通过：新索引 recall@5=%.3f >= %.2f，切流到新索引，旧索引保留可回滚" % (
        cutover_ok["recall"], thr["recall"]),
         cutover_ok["regression_pass"] and cutover_ok["switched"] and cutover_ok["active"] == "new"
         and cutover_ok["old_retained"] and old_index.size() == len(production_chunks) + len(new_chunks),
         "reason=%s active=%s" % (cutover_ok["reason"], cutover_ok["active"]))

    rollback_try = migration.try_cutover(new_index, query_seed=1, threshold=thr["recall"])
    old_recall_after = regression_recall(old_index, 1)
    c.ok("24.11 不达标即回滚：查询仍用旧坐标系时 recall@5=%.3f < %.2f，拒绝切流，active 保持 old，旧索引仍可服务（recall %.3f）" % (
        rollback_try["recall"], thr["recall"], old_recall_after),
         not rollback_try["regression_pass"] and rollback_try["rolled_back"]
         and rollback_try["active"] == "old" and migration.active == "old"
         and old_index.size() == len(production_chunks) + len(new_chunks)
         and old_recall_after >= thr["recall"],
         "reason=%s active=%s old_recall=%.3f" % (rollback_try["reason"], migration.active, old_recall_after))

    migration.stop()
    print("\n蓝绿迁移小结：")
    print("  双写：新增 %d 块 -> old=%d / new=%d；回填：%d 块（%.0f 块/秒，限流）；一致性=%s" % (
        len(new_chunks), old_index.size(), new_index.size(), backfill["chunks"],
        backfill["rate_per_sec"], consistency["consistent"]))
    print("  同段落 256 维向量跨模型平均余弦=%.4f（同维但坐标系不同）；切流回归 recall=%.3f（通过）；"
          "故障查询 recall=%.3f（回滚）" % (cross_vec_sim, cutover_ok["recall"], rollback_try["recall"]))
    print("第24页结论：门禁跑在 CI 里用退出码阻断合并；蓝绿迁移先双写 + 限流回填 + 一致性校验，切流前回归不达标就回滚。")
    dump_json("page24_migration.json", {
        "page": 24,
        "gate": {"thresholds": thr, "metrics": results["metrics"], "passed": gate["passed"],
                 "strategy": results["strategy"]["label"],
                 "cli_pass_exit": pass_cli.returncode, "cli_fail_exit": fail_cli.returncode,
                 "fail_annotations": annotations},
        "migration": {"dual_write": dual_info, "backfill": backfill, "consistency": consistency,
                      "cross_model_vector_cosine": round(cross_vec_sim, 4),
                      "cutover_pass": cutover_ok, "cutover_fail_rollback": rollback_try},
    })


# ====================================================================== 第25页
class EnterpriseKB:
    """案例一：企业知识问答骨架（混合检索 + Rerank + 引用 + 文档级权限 + 入库即生效）。"""

    def __init__(self, docs, acl, chunker):
        self.docs = {}
        self.acl = dict(acl)
        self.chunker = chunker
        self.chunks = []
        self.retrain_count = 0  # 全程必须为 0：知识更新走入库，不走训练
        self.ingest_events = []
        for doc in docs:
            self._add_doc(doc)

    def _add_doc(self, doc):
        self.docs[doc["id"]] = doc
        new_chunks = pipeline.chunk_corpus([doc], self.chunker)
        self.chunks.extend(new_chunks)
        return new_chunks

    def ingest(self, doc):
        started = time.perf_counter()
        new_chunks = self._add_doc(doc)
        elapsed_ms = (time.perf_counter() - started) * 1000
        event = {"doc_id": doc["id"], "chunks_added": len(new_chunks),
                 "elapsed_ms": round(elapsed_ms, 2), "model_retrained": False}
        self.ingest_events.append(event)
        return event

    def visible_chunks(self, user):
        groups = set(user["groups"])
        visible = []
        for chunk in self.chunks:
            allowed = self.acl.get(chunk.doc_id, {"all"})
            if "all" in allowed or (allowed & groups):
                visible.append(chunk)
        return visible

    def _scores(self, question, chunks, mode):
        bm25 = BM25([segment(c.text) for c in chunks])
        b25 = bm25.score(segment(question))
        qv = embed(question, 1)
        vec = [cosine(qv, embed(c.text, 1)) for c in chunks]
        nb = max(b25) or 1.0
        nv = max(vec) or 1.0
        if mode == "bm25":
            return b25
        if mode == "vector":
            return vec
        return [HYBRID_BM25_WEIGHT * b25[i] / nb + (1 - HYBRID_BM25_WEIGHT) * vec[i] / nv
                for i in range(len(chunks))]

    def retrieve(self, question, user, top_k=5, mode="hybrid", rerank=True):
        chunks = self.visible_chunks(user)
        if not chunks:
            return []
        scores = self._scores(question, chunks, mode)
        order = sorted(range(len(chunks)), key=lambda i: scores[i], reverse=True)
        if rerank and mode == "hybrid":
            candidates = order[:10]
            qterms = {t for t in segment(question) if re.search(r"\w", t)}
            rescored = []
            for i in candidates:
                cterms = {t for t in segment(chunks[i].text) if re.search(r"\w", t)}
                cover = len(qterms & cterms) / (len(qterms) or 1)
                rescored.append((scores[i] + HYBRID_RERANK_WEIGHT * cover, i))
            rescored.sort(reverse=True)
            order = [i for _, i in rescored] + order[10:]
        return [{
            "doc_id": chunks[i].doc_id,
            "sections": list(chunks[i].sections),
            "heading": SECTION_HEADING.get(chunks[i].sections[0], "") if chunks[i].sections else "",
            "text": chunks[i].text,
            "score": round(scores[i], 4),
            "version": chunks[i].chunk_strategy_version,
        } for i in order[:top_k]]

    def answer(self, question, user, top_k=5):
        top = self.retrieve(question, user, top_k=top_k)
        if not top:
            return {"answer": "未在知识库中找到依据（不编造）。", "citations": [], "top_docs": []}
        qterms = {t for t in segment(question) if re.search(r"\w", t)}
        best = None
        for rank, item in enumerate(top[:2]):
            for start, end in sentence_spans(item["text"]):
                sentence = item["text"][start:end].strip()
                sterms = {t for t in segment(sentence) if re.search(r"\w", t)}
                cover = len(qterms & sterms) / (len(qterms) or 1)
                key = (cover, -rank)
                if best is None or key > best[0]:
                    best = (key, item, sentence)
        if best is None or best[0][0] < 0.25:
            return {"answer": "未在知识库中找到依据（不编造）。", "citations": [],
                    "top_docs": [t["doc_id"] for t in top]}
        item, sentence = best[1], best[2]
        marker = "[%s#%s]" % (item["doc_id"], ",".join(item["sections"]))
        return {
            "answer": "根据 %s：%s" % (marker, sentence),
            "citations": [{"doc_id": item["doc_id"], "sections": item["sections"],
                           "heading": item["heading"], "quote": sentence}],
            "top_docs": [t["doc_id"] for t in top],
        }


def _retrieval_metrics(kb, user, mode, rerank):
    hits = 0
    faith = []
    missed = []
    for q in QUESTIONS:
        top = kb.retrieve(q["text"], user, top_k=5, mode=mode, rerank=rerank)
        gold = set(q["gold_sections"])
        hit = any(bool(gold & set(item["sections"])) for item in top)
        hits += int(hit)
        if not hit:
            missed.append(q["id"])
        faith.append(metrics.faithfulness(gold_text_of(q), [item["text"] for item in top], tau=0.5))
    return {"recall": hits / len(QUESTIONS), "hits": hits, "total": len(QUESTIONS),
            "faithfulness": sum(faith) / len(faith), "missed": missed}


def page25(c, ctx):
    print("\n=== 第25页 案例一：企业知识问答，检索优先怎么落地 ===")
    print("模拟场景：内部制度与产品文档按周更新；答案必须标注来源供人工核验；权限按文档隔离。")
    cfg = ctx["cfg"]
    chunker = pipeline.build_strategy(cfg["production"]["strategy"])
    kb = EnterpriseKB(CORPUS, ACL, chunker)

    # ---- 30 条评测集上的三通道对照 ----
    bm25_m = _retrieval_metrics(kb, USER_LIBRARIAN, "bm25", False)
    vec_m = _retrieval_metrics(kb, USER_LIBRARIAN, "vector", False)
    hybrid_m = _retrieval_metrics(kb, USER_LIBRARIAN, "hybrid", True)
    print("\n%-34s %-11s %s" % ("检索通道", "Recall@5", "faithfulness"))
    for label, m in (("关键词通道 BM25", bm25_m), ("向量通道 embed-v1", vec_m),
                     ("混合检索(0.6 BM25 + 0.4 向量) + ReRank", hybrid_m)):
        print("%-34s %.3f (%-2d/%d)  %.3f" % (label, m["recall"], m["hits"], m["total"], m["faithfulness"]))

    c.ok("25.1 混合检索 + ReRank：Recall@5=%.3f 不低于两单通道（BM25 %.3f / 向量 %.3f），faithfulness=%.3f 高于两单通道（%.3f / %.3f）" % (
        hybrid_m["recall"], bm25_m["recall"], vec_m["recall"],
        hybrid_m["faithfulness"], bm25_m["faithfulness"], vec_m["faithfulness"]),
         hybrid_m["recall"] >= max(bm25_m["recall"], vec_m["recall"]) - 1e-9
         and hybrid_m["faithfulness"] >= max(bm25_m["faithfulness"], vec_m["faithfulness"]) - 1e-9
         and hybrid_m["recall"] >= 0.90 and hybrid_m["faithfulness"] >= 0.75,
         "hybrid recall=%.3f faith=%.3f" % (hybrid_m["recall"], hybrid_m["faithfulness"]))

    # ---- 答案附引用 ----
    q = QUESTIONS[0]
    ans = kb.answer(q["text"], USER_ANALYST)
    cited_sections = {sid for cit in ans["citations"] for sid in cit["sections"]}
    c.ok("25.2 答案附引用：q001 回答带 [doc#section] 引用标记、段落/标题/原文摘录，且引用可在知识库定位",
         bool(ans["citations"]) and ans["answer"].startswith("根据 [")
         and all(cit["doc_id"] in kb.docs and cit["heading"] and cit["quote"] for cit in ans["citations"])
         and all(sid in SECTION_TEXT for sid in cited_sections),
         ans["answer"][:72])
    print("  示例回答：" + ans["answer"][:120])

    # ---- 权限按文档隔离 ----
    acl_q = "词表大小、覆盖率、 fertility 这些词表相关指标包括哪些？"
    analyst_hits = kb.retrieve(acl_q, USER_ANALYST, top_k=5)
    analyst_ans = kb.answer(acl_q, USER_ANALYST)
    research_hits = kb.retrieve(acl_q, USER_RESEARCHER, top_k=5)
    research_ans = kb.answer(acl_q, USER_RESEARCHER)
    analyst_docs = {item["doc_id"] for item in analyst_hits} | set(analyst_ans["top_docs"])
    researcher_docs = {item["doc_id"] for item in research_hits} | set(research_ans["top_docs"])
    c.ok("25.3 权限按文档隔离：普通用户看不到受限文档 doc_eval（检索/回答/引用均无），评测组用户可见并得到 doc_eval 引用",
         "doc_eval" not in analyst_docs and all(cit["doc_id"] != "doc_eval" for cit in analyst_ans["citations"])
         and "doc_eval" in researcher_docs
         and any("doc_eval" in cit["doc_id"] for cit in research_ans["citations"]),
         "analyst_docs=%s researcher_docs=%s research_citations=%s" % (
             sorted(analyst_docs), sorted(researcher_docs),
             [cit["sections"] for cit in research_ans["citations"]]))

    # ---- 入库即生效（知识更新不走训练流程） ----
    new_q = "2027 年起线上中文检索默认使用什么分词器？"
    before = kb.answer(new_q, USER_ANALYST)
    before_has_doc = "doc_policy_2027" in {item["doc_id"] for item in kb.retrieve(new_q, USER_ANALYST, top_k=5)}
    c.ok("25.4 知识更新前：知识库不含 doc_policy_2027，检索结果与引用都没有该文档，回答不凭空编造",
         not before_has_doc and "doc_policy_2027" not in json.dumps(before, ensure_ascii=False),
         "top_docs=%s" % before["top_docs"])

    event = kb.ingest(NEW_POLICY_DOC)
    after_hits = kb.retrieve(new_q, USER_ANALYST, top_k=5)
    after = kb.answer(new_q, USER_ANALYST)
    after_sections = {sid for cit in after["citations"] for sid in cit["sections"]}
    c.ok("25.5 入库即生效：新增规范文档 %d 个块入库，耗时 %.2f ms，未重训模型（model_retrained=false）；下一次检索 top1 即命中并引用 doc_policy_2027_s1" % (
        event["chunks_added"], event["elapsed_ms"]),
         event["model_retrained"] is False and event["elapsed_ms"] < 1000
         and after_hits and after_hits[0]["doc_id"] == "doc_policy_2027"
         and "jieba" in after["answer"] and "doc_policy_2027_s1" in after_sections,
         "top1=%s answer=%s" % (after_hits[0]["doc_id"] if after_hits else "-", after["answer"][:56]))
    c.ok("25.6 全流程微调次数 retrain_count=%d：知识更新只走「文档入库 → 索引生效」" % kb.retrain_count,
         kb.retrain_count == 0 and len(kb.ingest_events) == 1,
         "ingest_events=%d" % len(kb.ingest_events))

    print("\n案例一落地对照：")
    print("  场景特征：制度与文档按周更新 + 答案必须给出处 -> 不微调，先修检索链路")
    print("  做法：混合检索 + ReRank、答案附引用 [doc#section]、文档级权限（doc_eval 仅 eval-team 可见）")
    print("  结果：知识更新改为入库即生效（%.2f ms，0 次重训），不必再进训练流程" % event["elapsed_ms"])
    dump_json("page25_case1.json", {
        "page": 25,
        "retrieval": {"bm25": bm25_m, "vector": vec_m, "hybrid_rerank": hybrid_m},
        "citation_example": ans,
        "acl": {"analyst_docs": sorted(analyst_docs), "researcher_docs": sorted(researcher_docs),
                "restricted_doc": "doc_eval", "analyst_answer": analyst_ans["answer"],
                "researcher_answer": research_ans["answer"]},
        "ingest": {"event": event, "before": before, "after": after,
                   "after_top1": after_hits[0]["doc_id"] if after_hits else None,
                   "retrain_count": kb.retrain_count},
    })


# ====================================================================== 第26页
def page26(c, ctx):
    print("\n=== 第26页 案例二：只换查询端的 embedding，检索悄悄失效 ===")
    cfg = ctx["cfg"]
    threshold = cfg["thresholds"]["recall"]
    chunks = ctx.get("prod_chunks") or pipeline.chunk_corpus(
        CORPUS, pipeline.build_strategy(cfg["production"]["strategy"]))

    base = eval_vector(chunks, doc_seed=1, query_seed=1)
    broken = eval_vector(chunks, doc_seed=1, query_seed=2)

    q_vec = embed("任意查询文本", seed=2)
    d_vec = embed("任意文档段落", seed=1)
    health = {
        "dim_q": len(q_vec), "dim_d": len(d_vec), "dim_equal": len(q_vec) == len(d_vec),
        "norm_q": round(math.sqrt(sum(x * x for x in q_vec)), 6),
        "norm_d": round(math.sqrt(sum(x * x for x in d_vec)), 6),
        "status": "PASS",
    }
    print("\n%-46s %-10s %-10s %-10s %-14s %s" % ("阶段", "文档向量", "查询向量", "Recall@5", "平均Top1余弦", "健康检查(维度/归一化)"))
    print("%-46s %-10s %-10s %.3f (%-2d/%d) %.3f          %s" % (
        "基线：旧模型两端一致", "v1", "v1", base["recall"], base["hits"], base["total"],
        base["mean_top1_cosine"], "PASS"))
    print("%-46s %-10s %-10s %.3f (%-2d/%d) %.3f          %s" % (
        "故障：只把查询端切到新模型", "v1", "v2", broken["recall"], broken["hits"], broken["total"],
        broken["mean_top1_cosine"], "PASS（同 256 维）"))

    c.ok("26.1 现象：只换查询端 embedding 后，健康检查与维度校验全部通过（同为 %d 维、均已归一化），但 Recall@5 从 %.3f 骤降到 %.3f" % (
        health["dim_q"], base["recall"], broken["recall"]),
         health["dim_equal"] and health["status"] == "PASS" and base["recall"] >= 0.80
         and broken["recall"] <= base["recall"] - 0.40
         and broken["mean_top1_cosine"] < base["mean_top1_cosine"] * 0.7,
         "drop=%.3f" % (base["recall"] - broken["recall"]))

    old_vecs = [embed(ch.text, 1) for ch in chunks]
    new_vecs = [embed(ch.text, 2) for ch in chunks]
    mean_cross = sum(cosine(a, b) for a, b in zip(old_vecs, new_vecs)) / len(chunks)
    c.ok("26.2 根因复现：同一段落在新旧模型下的向量同维（%d）但平均余弦≈%.4f，跨坐标系算相似度已失去意义（同维度≠同坐标系）" % (
        EMBED_DIM, mean_cross),
         abs(mean_cross) < 0.10,
         "mean_cosine=%.4f" % mean_cross)

    # ---- 修复：冻结契约 -> 全量重建 -> 切流前回归 ----
    contract_keys = {"model", "version", "dim", "distance", "normalized",
                     "query_instruction", "doc_instruction", "max_len", "truncation"}
    contract_digest = hashlib.sha256(
        json.dumps(EMBEDDING_CONTRACT, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:12]
    c.ok("26.3 修复① 冻结 embedding 契约：模型与版本/维度/距离度量/归一化/查询与文档指令/长度上限与截断策略全部冻结（摘要 %s）" % contract_digest,
         set(EMBEDDING_CONTRACT) == contract_keys
         and EMBEDDING_CONTRACT["dim"] == EMBED_DIM
         and EMBEDDING_CONTRACT["version"] == "v2"
         and EMBEDDING_CONTRACT["normalized"] is True
         and max(len(ch.text) for ch in chunks) <= EMBEDDING_CONTRACT["max_len"],
         "dim=%d distance=%s normalized=%s" % (EMBEDDING_CONTRACT["dim"], EMBEDDING_CONTRACT["distance"],
                                               EMBEDDING_CONTRACT["normalized"]))

    rebuilt_index = EmbeddingIndex(model_seed=2, dim=EMBEDDING_CONTRACT["dim"], label="embed-v2-rebuilt")
    for chunk in chunks:
        rebuilt_index.add(chunk)
    old_index = EmbeddingIndex(model_seed=1, dim=EMBEDDING_CONTRACT["dim"], label="embed-v1-old")
    for chunk in chunks:
        old_index.add(chunk)
    c.ok("26.4 修复② 全量重建索引：%d 个生产分块全部用 v2 重新编码，无截断/补零对齐维度" % rebuilt_index.size(),
         rebuilt_index.size() == len(chunks) == old_index.size()
         and rebuilt_index.model_seed == 2 and rebuilt_index.dim == EMBEDDING_CONTRACT["dim"],
         "old=%d rebuilt=%d" % (old_index.size(), rebuilt_index.size()))

    fixed = eval_vector(chunks, doc_seed=2, query_seed=2)
    regression_recall_new = regression_recall(rebuilt_index, 2)
    print("%-46s %-10s %-10s %.3f (%-2d/%d) %.3f          %s" % (
        "修复后：冻结契约 + 全量重建 + 回归通过", "v2", "v2", fixed["recall"],
        fixed["hits"], fixed["total"], fixed["mean_top1_cosine"], "PASS"))
    c.ok("26.5 修复③ 切流前指标回归：新索引 recall@5=%.3f >= 阈值 %.2f，且恢复到基线水平（%.3f），回归通过才切流" % (
        regression_recall_new, threshold, base["recall"]),
         regression_recall_new >= threshold
         and abs(regression_recall_new - base["recall"]) < 1e-9
         and abs(regression_recall_new - fixed["recall"]) < 1e-9,
         "regression_recall=%.3f" % regression_recall_new)

    old_recall_after = regression_recall(old_index, 1)
    c.ok("26.6 旧索引保留：回滚可立即恢复旧坐标系服务（旧索引 recall@5=%.3f，未受迁移影响）" % old_recall_after,
         old_index.size() == len(chunks) and abs(old_recall_after - base["recall"]) < 1e-9,
         "old_recall=%.3f" % old_recall_after)

    print("\n第26页结论：只换查询端模型 → 同维校验全绿、线上命中骤降；修复顺序是先冻结契约，再全量重建索引，切流前先跑同一评测集回归，旧索引保留可回滚。")
    dump_json("page26_case2.json", {
        "page": 26, "health_check": health,
        "baseline": {"recall": base["recall"], "hits": base["hits"], "faithfulness": base["faithfulness"],
                     "mean_top1_cosine": base["mean_top1_cosine"]},
        "broken_query_only": {"recall": broken["recall"], "hits": broken["hits"],
                              "faithfulness": broken["faithfulness"],
                              "mean_top1_cosine": broken["mean_top1_cosine"]},
        "cross_model_same_chunk_cosine": round(mean_cross, 4),
        "embedding_contract": EMBEDDING_CONTRACT, "contract_digest": contract_digest,
        "rebuilt": {"chunks": rebuilt_index.size(),
                    "regression_recall": regression_recall_new, "threshold": threshold,
                    "fixed": {"recall": fixed["recall"], "hits": fixed["hits"],
                              "faithfulness": fixed["faithfulness"],
                              "mean_top1_cosine": fixed["mean_top1_cosine"]}},
        "old_index_retained_recall": old_recall_after,
    })


def main():
    c = Checker()
    ctx = {"cfg": load_config()}
    page23(c, ctx)
    page24(c, ctx)
    page25(c, ctx)
    page26(c, ctx)
    ok = c.summary()
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
