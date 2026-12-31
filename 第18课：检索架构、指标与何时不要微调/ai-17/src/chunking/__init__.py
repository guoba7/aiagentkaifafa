"""分块策略：fixed（固定窗口，词边界对齐）与 sentence（语义边界，不切句）。

两个策略的差异就是 A/B 要对比的核心：
- fixed 按固定字符窗口切，可能切断句子（体现「切碎语义」的代价）
- sentence 只按句子边界切，语义完整但块大小不均

每个 Chunk 携带 chunkStrategyVersion，用于回溯是哪个策略/版本/参数产生的。
"""
from dataclasses import dataclass, field

from src.tokenizer import sentence_spans, word_spans


@dataclass
class Chunk:
    text: str
    start: int          # 在文档拼接文本中的起始偏移（字符）
    end: int            # 结束偏移
    sections: list = field(default_factory=list)   # 与该块有区间重叠的段落 id
    doc_id: str = ""
    chunk_strategy_version: str = ""                # 追溯用：策略名@版本(参数)

    def to_dict(self) -> dict:
        # 序列化时统一用 camelCase 的 chunkStrategyVersion，便于下游/前端识别
        return {
            "doc_id": self.doc_id,
            "start": self.start,
            "end": self.end,
            "text": self.text,
            "sections": self.sections,
            "chunkStrategyVersion": self.chunk_strategy_version,
        }


class ChunkStrategy:
    name = "base"
    version = "v1"

    def chunk(self, text: str) -> list:
        raise NotImplementedError

    def signature(self) -> str:
        """返回参数签名，拼进 chunkStrategyVersion 以便复现。"""
        return ""

    def _stamp(self, chunk: Chunk) -> Chunk:
        chunk.chunk_strategy_version = f"{self.name}@{self.version}({self.signature()})"
        return chunk


class FixedSizeChunk(ChunkStrategy):
    """固定字符窗口 + overlap，块尾对齐到词边界（可切断句子，但不切断词）。"""

    name = "fixed"

    def __init__(self, target_chars: int = 45, overlap_chars: int = 10):
        self.target = target_chars
        self.overlap = overlap_chars

    def signature(self) -> str:
        return f"target={self.target},overlap={self.overlap}"

    def chunk(self, text: str) -> list:
        chunks = []
        n = len(text)
        if n == 0:
            return chunks
        word_ends = [e for _, _, e in word_spans(text)]
        start = 0
        while start < n:
            end = min(start + self.target, n)
            # 块尾对齐词边界：在 (start, end] 内取最靠后的词边界，避免把词切开
            cands = [e for e in word_ends if start < e <= end]
            if cands:
                end = max(cands)
            chunks.append(self._stamp(Chunk(text[start:end], start, end)))
            if end >= n:
                break
            # 下一块起点回退 overlap 个字符；max(..., start+1) 防止 overlap 过大导致原地踏步
            start = max(end - self.overlap, start + 1)
        return chunks


class SentenceChunk(ChunkStrategy):
    """句子边界切分，贪心合并到不超过 max_chars，绝不切断句子。"""

    name = "sentence"

    def __init__(self, max_chars: int = 45):
        self.max_chars = max_chars

    def signature(self) -> str:
        return f"max={self.max_chars}"

    def chunk(self, text: str) -> list:
        chunks = []
        spans = sentence_spans(text)
        if not spans:
            return chunks
        cur_s, cur_e = spans[0]
        for s, e in spans[1:]:
            if e - cur_s <= self.max_chars:
                cur_e = e  # 还能装下，继续合并
            else:
                # 装不下就落一块；若单个句子超长，则它自成一块（宁超长也不切句）
                chunks.append(self._stamp(Chunk(text[cur_s:cur_e], cur_s, cur_e)))
                cur_s, cur_e = s, e
        chunks.append(self._stamp(Chunk(text[cur_s:cur_e], cur_s, cur_e)))
        return chunks
