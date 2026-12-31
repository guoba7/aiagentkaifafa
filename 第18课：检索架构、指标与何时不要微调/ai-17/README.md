# 分块策略 A/B 评测系统

用真实问句（recall@5 检索触发）对比不同分块策略喂给检索后的命中效果，判定哪个分块策略胜出。分词标准被固化为可复现的规范，每个分块携带 `chunkStrategyVersion` 便于回溯。

## 核心思路

```
语料(LLM 分词知识) ──策略A分块──→ 块集A ─┐
                                          ├─→ 问句 → BM25 检索 top-5 → recall@5
                   ──策略B分块──→ 块集B ─┘
                                          ↓
                       A/B 命中率对比 → 符号检验 → 胜者
```

- **分词标准**：归一化（NFC / 全角转半角 / 空白折叠 / 去控制字符）+ 三层度量（token 主 / char 辅 / word 语义）+ jieba 分词器锁定
- **分块策略**：A = `fixed`（固定字符窗口 + overlap，块尾对齐词边界，可切断句子）；B = `sentence`（句子边界切分，贪心合并，绝不切断句子）
- **检索**：Okapi BM25，问句与块经 jieba 分词后打分，取 top-5
- **胜负判定**：recall@5（命中 gold 段落所在块的比例）+ 精确双侧符号检验

## 目录结构

```
chunk-ab/
├── config/
│   ├── tokenizer.yaml          # 分词标准配置（归一化规则、分词器锁定、token 计数）
│   └── strategies.yaml         # A/B 分块策略参数
├── data/
│   ├── corpus.json             # 语料：文档 -> 段落(section)，LLM 分词知识
│   ├── questions.json          # 问句集：每题标注 gold_sections
│   └── output/                 # 运行产物（见下）
├── src/
│   ├── tokenizer/              # 分词标准：归一化 + 三层计数 + 词/句边界
│   ├── chunking/               # 分块策略：fixed / sentence
│   ├── retriever.py            # BM25 检索器
│   ├── stats.py                # recall@5 + 符号检验
│   ├── report.py               # 生成自包含 HTML 展示页
│   └── main.py                 # 入口：串联全流程
└── requirements.txt
```

## 数据格式

**corpus.json** —— 语料按「文档 → 段落」组织，段落是 ground truth 的最小单位：

```json
{
  "documents": [
    {
      "id": "doc_bpe",
      "title": "BPE（Byte Pair Encoding）",
      "sections": [
        {"id": "doc_bpe_s1", "heading": "原理", "text": "..."}
      ]
    }
  ]
}
```

**questions.json** —— 每题标注它对应哪个（些）段落：

```json
{
  "questions": [
    {"id": "q001", "text": "BPE 每一轮把哪两个挨着的符号拼起来，是看什么数值决定的？",
     "gold_sections": ["doc_bpe_s1"]}
  ]
}
```

`gold_sections` 是 recall@5 的判据：检索出的 top-5 块中，只要有一个块与任意 gold 段落有区间重叠，即记为命中。

## 快速开始

```bash
pip install -r requirements.txt
python3 src/main.py
```

运行后终端输出 A/B 的 recall@5、胜负统计与符号检验 p 值，并生成展示页。

## 输出产物

运行后写入 `data/output/`：

| 文件 | 说明 |
|---|---|
| `report.html` | 自包含展示页：概览卡片 + 逐题命中表（差异题高亮）+ top5 详情 |
| `results.json` | 结构化结果（策略指标、对比、逐题 A/B 命中与 top5） |
| `chunks_fixed.json` | A 策略分块落盘，每个 chunk 带 `chunkStrategyVersion` |
| `chunks_sentence.json` | B 策略分块落盘，同上 |

## 分词标准与 chunkStrategyVersion

**三层度量**（`src/tokenizer`）：

- `token`（主）：目标模型官方 tokenizer（优先 tiktoken `cl100k_base`），缺失时回退字符数近似
- `char`（辅）：去空白后的字符数，跨模型可读
- `word`（语义）：jieba 分词结果，用于校验块边界不切词

**块边界规则**：句子边界 > 词边界，禁止词内断开；overlap 起点同样对齐边界。

**chunkStrategyVersion**：每个分块落盘时携带 `fixed@v1(target=45,overlap=10)` 或 `sentence@v1(max=45)` 形式的版本签名，含策略名、版本与参数，便于回溯某一块是哪个策略版本产生的。

## 当前结果（示例）

| 策略 | recall@5 |
|---|---|
| A · fixed(target=45,overlap=10) | 0.900 (27/30) |
| B · sentence(max=45) | 0.933 (28/30) |

符号检验 p=1.0，无显著差异。BM25 词面检索对分块粒度不敏感，若要拉开差距建议换 embedding 检索或扩样本量。
