"""忠实度（faithfulness / groundedness）确定性度量。

离线、可复现：把「应被忠实复现的答案」按句切分，逐句判定其内容词是否被
检索到的上下文覆盖。忠实度 = 被支撑的句子占比。

与 recall@k 的区别：recall 是「gold 段落所在块是否进 top-k」的二元命中；
忠实度给出「检索到的上下文能在多大程度上支撑完整答案」的逐级打分，
会惩罚「命中但只捞到片段」的情况。
"""
import re

from src.tokenizer import normalize, segment, sentence_spans

_PUNCT_ONLY = re.compile(r"^\W+$")


def content_tokens(text: str) -> list:
    """内容词：jieba 分词后去掉纯标点/符号，用于覆盖判定。"""
    return [t for t in segment(text) if not _PUNCT_ONLY.match(t)]


def faithfulness(answer: str, context_chunks: list, tau: float = 0.5) -> float:
    """忠实度：答案语句中被上下文覆盖的比例。

    :param answer: 应被忠实复现的答案文本（默认取 gold 段落原文）
    :param context_chunks: 检索到的上下文块文本列表
    :param tau: 一句中内容词被覆盖比例达到 tau 即判为「有据」
    """
    ctx = set()
    for c in context_chunks:
        ctx.update(content_tokens(c))
    if not ctx:
        return 0.0

    ans = normalize(answer)
    supported = 0
    total = 0
    for s, e in sentence_spans(ans):
        toks = content_tokens(ans[s:e])
        if not toks:
            continue
        total += 1
        cover = sum(1 for t in toks if t in ctx) / len(toks)
        if cover >= tau:
            supported += 1
    return supported / total if total else 0.0
