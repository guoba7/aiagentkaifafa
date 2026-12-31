"""分词标准实现：归一化 + 三层度量 + 分词器适配。

三层度量：token(主，模型官方 tokenizer，缺失时回退 char)、
char(辅，去空白字符数)、word(语义，jieba 分词)。

归一化是整套系统可复现的前提：A/B 两套分块策略必须在完全相同的
文本上操作，否则对比结果不可信。因此所有入口文本都要先过 normalize。
"""
import re
import unicodedata

try:
    import jieba
    _HAS_JIEBA = True
except ImportError:  # 无 jieba 时回退字符级，保证脚本仍可运行
    jieba = None
    _HAS_JIEBA = False


def normalize(text: str) -> str:
    """文本标准化：NFC -> 全角转半角 -> 换行统一/空白折叠 -> 去控制字符。"""
    if not text:
        return ""
    # Unicode NFC 归一化：把等价字符统一成同一码位，避免 A/B 因字形差异出现不同切分
    text = unicodedata.normalize("NFC", text)
    # 全角 -> 半角：全角空格 U+3000 与 ASCII 全角区 U+FF01..U+FF5E
    # 减 0xFEE0 即得对应半角码位（如 Ａ=U+FF21 -> A=U+0041）
    out = []
    for ch in text:
        code = ord(ch)
        if code == 0x3000:
            out.append(" ")
        elif 0xFF01 <= code <= 0xFF5E:
            out.append(chr(code - 0xFEE0))
        else:
            out.append(ch)
    text = "".join(out)
    # 换行统一 + 空白折叠：保证分块时句子边界判定一致
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    # 去控制字符（保留 \n 作为句子边界）；用 category 判断而非显式列表，更完整
    text = "".join(ch for ch in text if ch == "\n" or unicodedata.category(ch) != "Cc")
    return text


def segment(text: str) -> list:
    """返回去空白后的分词序列（jieba 词序列；无 jieba 时退化为字符序列）。"""
    text = normalize(text)
    if _HAS_JIEBA:
        return [w for w in jieba.lcut(text) if w.strip()]
    return [ch for ch in text if not ch.isspace()]


def count_chars(text: str) -> int:
    """char 层度量：去空白后的字符数（跨模型可读）。"""
    return len([ch for ch in normalize(text) if not ch.isspace()])


def count_words(text: str) -> int:
    """word 层度量：jieba 分词后的词数（用于语义完整性校验）。"""
    return len(segment(text))


def count_tokens(text: str) -> int:
    """token 层度量：模型官方 tokenizer（优先 tiktoken cl100k_base）。

    缺失时回退 char 近似（中文 1 字约 1 token，作为一级近似可接受），
    但生产评测应显式锁定模型 tokenizer 以保证可复现。
    """
    try:
        import tiktoken
        enc = tiktoken.get_encoding("cl100k_base")
        return len(enc.encode(normalize(text)))
    except Exception:
        return count_chars(text)


_SENT_END = re.compile(r"[。！？；\n]")


def sentence_spans(text: str) -> list:
    """返回每个句子的 [start, end) 区间，句末标点并入当前句。

    用于 sentence 分块策略：只有知道句子边界在哪，才能保证不把句子切开。
    """
    spans = []
    start = 0
    for m in _SENT_END.finditer(text):
        spans.append((start, m.end()))
        start = m.end()
    if start < len(text):  # 末尾无标点的残句也要收进来
        spans.append((start, len(text)))
    return [s for s in spans if s[0] < s[1]]


def word_spans(text: str) -> list:
    """返回每个词的 (word, start, end)，用于块边界对齐（禁止词内断开）。

    jieba.tokenize 会带上原始偏移，正好用来把块的结束位置对齐到词边界。
    """
    if _HAS_JIEBA:
        return [(w, s, e) for w, s, e in jieba.tokenize(text)]
    return [(text[i], i, i + 1) for i in range(len(text))]
