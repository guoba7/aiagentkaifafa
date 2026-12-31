"""BM25 检索器（Okapi BM25），离线可复现。

选 BM25 而非 embedding 的原因：无需 API/模型，结果可复现，且与分词标准直接挂钩——
分块粒度 + 分词方式会直接影响词项在块内的共现，进而影响 BM25 得分。
"""
import math
from collections import Counter


class BM25:
    def __init__(self, corpus, k1: float = 1.5, b: float = 0.75):
        self.corpus = corpus          # list[list[str]]：每个块的分词结果
        self.N = len(corpus)
        self.k1 = k1                  # 词频饱和参数
        self.b = b                    # 长度归一化参数
        self.doc_len = [len(d) for d in corpus]
        self.avgdl = sum(self.doc_len) / self.N if self.N else 0.0

        # 文档频率 df：包含某词项的块数，用于算 idf
        self.df = Counter()
        for doc in corpus:
            for term in set(doc):
                self.df[term] += 1
        # idf 用 BM25 的平滑形式：log((N - df + 0.5)/(df + 0.5) + 1)
        self.idf = {
            t: math.log((self.N - df + 0.5) / (df + 0.5) + 1.0)
            for t, df in self.df.items()
        }
        self.doc_freqs = [Counter(d) for d in corpus]

    def score(self, query_tokens) -> list:
        """返回每个块对该查询的 BM25 得分。"""
        scores = [0.0] * self.N
        for t in query_tokens:
            idf = self.idf.get(t)
            if idf is None:
                continue  # 查询词不在任何块中，跳过
            for i in range(self.N):
                f = self.doc_freqs[i].get(t, 0)
                if f == 0:
                    continue
                dl = self.doc_len[i] or 1
                # 长度归一化：块越长，tf 的饱和越高，防止长块靠词频堆分
                denom = f + self.k1 * (1.0 - self.b + self.b * dl / (self.avgdl or 1))
                scores[i] += idf * (f * (self.k1 + 1.0)) / denom
        return scores

    def top_k(self, query_tokens, k: int = 5) -> list:
        """返回得分最高的 k 个块的索引。"""
        scores = self.score(query_tokens)
        order = sorted(range(self.N), key=lambda i: scores[i], reverse=True)
        return order[:k]
