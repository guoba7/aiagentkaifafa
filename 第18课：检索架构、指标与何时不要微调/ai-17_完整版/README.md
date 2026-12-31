# 分块策略评测系统（CI 质量门禁）

用真实问句（recall@5 检索触发）评测分块策略的检索与忠实度，并把结果接进 CI 作为质量闸：
**召回 ≥ 0.80、忠实度 ≥ 0.75**。分词标准被固化为可复现的规范，每个分块携带 `chunkStrategyVersion` 便于回溯。

## 核心思路

```
语料(LLM 分词知识) ──生产策略分块──→ 块集 ─┐
                                          ├─→ 问句 → BM25 检索 top-5 ─┬→ recall@5（召回）
                                          │                          └→ faithfulness（忠实度）
                                          ↓
                                    阈值门禁 → PASS / FAIL → CI 退出码
```

- **召回 recall@5**：检索出的 top-5 块中，只要有一个与 gold 段落区间重叠即命中。
- **忠实度 faithfulness**：参考答案（gold 段落原文）按句切分，逐句判定其内容词是否被检索上下文覆盖；忠实度 = 被支撑的句子占比（离线、可复现）。
- **门禁**：召回 ≥ 0.80、忠实度 ≥ 0.75，任一下限不达标即非零退出，CI 判失败。

## 蓝绿迁移

原来的系统长期以 A/B（fixed vs sentence）并跑对比（蓝绿）。现迁移为**单一生产策略**：

- A/B 对比（`compare`）降级为离线研究工具，不参与 CI。
- 生产策略锁定 `sentence`（A/B 中召回略优、语义完整不切句）。
- 忠实度门禁驱动优化：`sentence` 块长 45 → 80 字，忠实度 0.683 → 0.778（召回 0.933 不变）。

| 策略 | recall@5 | faithfulness |
|---|---|---|
| **生产 · sentence(max=80)** | **0.933 (28/30)** | **0.778** |
| A · fixed(45,10)（历史基线） | 0.900 (27/30) | 0.739 |
| B · sentence(45)（历史基线） | 0.933 (28/30) | 0.683 |

## 快速开始

```bash
pip install -r requirements.txt

# CI 默认：单一生产策略评测 + 门禁（失败非零退出）
python3 -m src.cli evaluate

# 离线研究：A/B 策略对比
python3 -m src.cli compare

# 基于已有 results.json 重跑门禁
python3 -m src.cli gate
```

`evaluate` 通过时的输出示例：

```
生产策略: sentence(max=80)
  召回  recall@5    = 0.933 (28/30)
  忠实度 faithfulness = 0.778
  门禁 recall: 0.933 >= 0.8  [PASS]
  门禁 faithfulness: 0.778 >= 0.75  [PASS]
  总判定: PASS
```

## CI 门禁

`.github/workflows/eval.yml` 在 `push` / `pull_request` 时：

1. 装依赖（`pip install -r requirements.txt`）；
2. 跑 `python3 -m src.cli evaluate`；
3. 门禁通过 → 退出码 0，任务绿；任一指标低于阈值 → 退出码 1，任务红，并在 `config/eval.yaml` 上打 `::error` 注解；
4. 无论成败，`data/output/`（报告 + 结果 JSON）作为 artifact 上传，便于回看逐题明细。

本地模拟 CI 判定（不重跑评测，直接读已有 `results.json`）：

```bash
python3 -m src.cli gate && echo PASS || echo FAIL
```

## 目录结构

```
chunk-ab/
├── config/
│   ├── eval.yaml               # 门禁阈值 + 生产策略 + A/B 策略（实际驱动评测）
│   ├── tokenizer.yaml          # 分词标准配置（文档）
│   └── strategies.yaml         # 分块策略参数（文档，历史遗留）
├── data/
│   ├── corpus.json             # 语料：文档 -> 段落(section)，LLM 分词知识
│   ├── questions.json          # 问句集：每题标注 gold_sections
│   └── output/                 # 运行产物（见下）
├── src/
│   ├── config.py               # 加载 eval.yaml（缺失时回退默认值）
│   ├── tokenizer/              # 分词标准：归一化 + 三层计数 + 词/句边界
│   ├── chunking/               # 分块策略：fixed / sentence
│   ├── retriever.py            # BM25 检索器
│   ├── metrics.py              # 忠实度（faithfulness）确定性度量
│   ├── stats.py                # recall@5 + 符号检验
│   ├── gate.py                 # CI 质量门禁（阈值判定 + 退出码）
│   ├── report.py               # 生成自包含 HTML 展示页
│   ├── main.py                 # 流水线：evaluate（生产）/ compare（A/B）
│   └── cli.py                  # 命令行入口
├── .github/workflows/eval.yml  # CI：安装依赖 -> 跑门禁 -> 上传产物
└── requirements.txt
```

## 配置参考（config/eval.yaml）

```yaml
thresholds:
  recall: 0.80        # 召回 @5 下限
  faithfulness: 0.75  # 忠实度下限

retrieval:
  top_k: 5            # 检索取前 k 块

faithfulness:
  tau: 0.5            # 一句内容词被上下文覆盖 >= tau 才判「有据」

production:
  strategy:           # 蓝绿迁移后锁定的唯一生产策略（CI 只跑这条）
    type: sentence
    max_chars: 80

strategies:           # 离线 A/B 对比用（compare 模式）
  A: { type: fixed, target_chars: 45, overlap_chars: 10 }
  B: { type: sentence, max_chars: 45 }
```

缺省（缺 `pyyaml` 或文件缺失）时回退到 `src/config.py` 里的内置默认值，保证脚本仍可运行。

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

`gold_sections` 同时是召回与忠实度的判据：召回看「gold 段所在块是否进 top-5」，忠实度看「gold 段原文的句子被检索上下文覆盖的比例」。

## 忠实度（faithfulness）定义

离线、可复现的确定性度量，不依赖 LLM：

1. 取该题的参考答案 = 所有 gold 段落原文拼接（归一化后）。
2. 按句切分（`sentence_spans`，句末标点 `。！？；\n` 断句）。
3. 对每句取内容词（jieba 分词，去掉纯标点），计算其被检索 top-5 上下文词集覆盖的比例；覆盖率 ≥ `tau`（默认 0.5）即判「有据」。
4. 忠实度 = 有据句数 / 总句数，对全部问句求平均。

与 recall 的区别：recall 是「命中/未命中」的二元判定；忠实度给出「检索上下文能在多大程度上支撑完整答案」的逐级打分，会惩罚「命中但只捞到片段」的情况。上文的块长优化正是忠实度门禁暴露出的真实问题。

## 输出产物

运行后写入 `data/output/`：

| 文件 | 说明 |
|---|---|
| `report.html` | 自包含展示页：指标卡片 + 门禁判定 + 逐题命中/忠实度 + top5 详情 |
| `results.json` | 生产策略结构化结果（指标、门禁、逐题明细） |
| `gate.json` | 门禁逐项判定（value / threshold / pass） |
| `comparison.json` | A/B 对比结果（仅 `compare` 模式） |
| `chunks_prod.json` | 生产策略分块落盘，每个 chunk 带 `chunkStrategyVersion` |
| `chunks_a.json` / `chunks_b.json` | A/B 策略分块落盘（仅 `compare` 模式） |

## 分词标准与 chunkStrategyVersion

**三层度量**（`src/tokenizer`）：

- `token`（主）：目标模型官方 tokenizer（优先 tiktoken `cl100k_base`），缺失时回退字符数近似
- `char`（辅）：去空白后的字符数，跨模型可读
- `word`（语义）：jieba 分词结果，用于校验块边界不切词

**块边界规则**：句子边界 > 词边界，禁止词内断开；overlap 起点同样对齐边界。

**chunkStrategyVersion**：每个分块落盘时携带 `sentence@v1(max=80)` 或 `fixed@v1(target=45,overlap=10)` 形式的版本签名，含策略名、版本与参数，便于回溯某一块是哪个策略版本产生的。
