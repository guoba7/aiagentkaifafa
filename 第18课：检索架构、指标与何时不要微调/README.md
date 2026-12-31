# 第18课：检索架构、指标与何时不要微调

- **课程名称**：检索架构、指标与何时不要微调
- **所属模块**：模块四 · RAG 与检索工具
- **对应节次**：4-1 节
- **课程观看链接**：https://kj7tb.xetslk.com/sl/4u36pi
- **课件与课件源**：[飞书学习资料库](https://my.feishu.cn/docx/Q26rdFQ9Jo7SXRxgvAdcUCg7nJd)（在对应节次查看课件）

本课课件为 [`RAG检索架构与微调决策指南.pdf`](./RAG检索架构与微调决策指南.pdf)（27 页）：问题定位 → 检索架构 → 评估指标 → 技术决策 → **实操与案例（第23-26页）**。目录内附两个可运行参考工程 `ai-17/`（A/B 评测版）与 `ai-17_完整版/`（召回 + 忠实度 + 门禁 + 蓝绿迁移），以及把课件第23-26页实操与案例逐条跑通的驱动脚本 `practice23_26.py` 和终端过程文档。

## 文件导航（点击打开，新页面）

### 课件与实操记录

- [**RAG检索架构与微调决策指南.pdf**](./RAG检索架构与微调决策指南.pdf) — 本课课件（27 页）；第23-26页为实操一、实操二、案例一、案例二
- [**第23-26页实操与案例终端交互过程.md**](./第23-26页实操与案例终端交互过程.md) — 第23-26页的终端命令、逐字输出、逐页判读与实现边界
- [**practice23_26.py**](./practice23_26.py) — 第23-26页实操与案例驱动脚本（30 条断言；复用 `ai-17_完整版` 模块，不修改其源码）

### 参考工程：ai-17_完整版（CI 质量门禁版）

- [**ai-17_完整版/README.md**](./ai-17_完整版/README.md) — 生产策略评测 + 召回/忠实度门禁 + A/B 对比 + 蓝绿迁移说明
- [**ai-17_完整版/config/eval.yaml**](./ai-17_完整版/config/eval.yaml) — 门禁阈值（召回 ≥ 0.80、忠实度 ≥ 0.75）、生产策略 `sentence(max=80)`、A/B 策略
- [**ai-17_完整版/src/cli.py**](./ai-17_完整版/src/cli.py) — `evaluate` / `compare` / `gate` 命令行入口
- [**ai-17_完整版/src/main.py**](./ai-17_完整版/src/main.py) — 流水线：分块 → BM25 top-5 → 召回@5 + 忠实度 → 门禁 / A/B
- [**ai-17_完整版/src/gate.py**](./ai-17_完整版/src/gate.py) — 阈值判定与退出码依据
- [**ai-17_完整版/src/chunking/__init__.py**](./ai-17_完整版/src/chunking/__init__.py) — `fixed` 与 `sentence` 分块策略（携带 `chunkStrategyVersion`）
- [**ai-17_完整版/src/metrics.py**](./ai-17_完整版/src/metrics.py) — 忠实度（faithfulness）确定性度量
- [**ai-17_完整版/src/retriever.py**](./ai-17_完整版/src/retriever.py) — Okapi BM25 检索器
- [**ai-17_完整版/.github/workflows/eval.yml**](./ai-17_完整版/.github/workflows/eval.yml) — CI：装依赖 → 跑门禁 → always 上传 `data/output/`
- [**ai-17_完整版/data/questions.json**](./ai-17_完整版/data/questions.json) — 30 条真实问句与 `gold_sections`

### 参考工程：ai-17（A/B 评测版）

- [**ai-17/README.md**](./ai-17/README.md) — 分块策略 A/B（fixed vs sentence）与 recall@5 符号检验说明
- [**ai-17/src/main.py**](./ai-17/src/main.py) — A/B 对比入口

### 本次运行产物

- [**practice_output/page23_ab.json**](./practice_output/page23_ab.json) — 第23页：四套切法 Recall@5 / faithfulness / 漏检题号 / chunkStrategyVersion
- [**practice_output/page24_migration.json**](./practice_output/page24_migration.json) — 第24页：门禁退出码与注解、双写/回填/一致性/切流与回滚
- [**practice_output/page25_case1.json**](./practice_output/page25_case1.json) — 第25页：三通道指标、引用示例、ACL 对照、入库前后
- [**practice_output/page26_case2.json**](./practice_output/page26_case2.json) — 第26页：健康检查、基线/故障/修复指标、embedding 契约
- `ai-17_完整版/data/output/` — CLI 运行产物：`report.html`（生产门禁视图）、`results.json`、`gate.json`、`comparison.json`、`chunks_*.json`

## 第23-26页实测结论（2026-12-31）

课件第23页表内 Recall@5（0.62 / 0.74 / 0.71）原文标注「数值为示意，非实测」；下表是在本机 30 条真实问句语料上的真实实测值。

| 课件页 | 实操 / 案例 | 实测结论 |
|---|---|---|
| 第23页 | 实操一：分块 A/B，用真实问句定胜负 | BM25 Recall@5：固定 0.900 / 结构 0.933 / 语义 0.933（差 1 题，p=1.0 不显著）；faithfulness：结构 0.967 最高、固定 0.739 最低；向量通道：语义 0.900 最高、固定 0.833 最低 |
| 第24页 | 实操二：评测接进 CI，迁移走蓝绿 | 门禁 PASS 退出码 0；不达标退出码 1 + 2 条 `::error` 注解；双写 2 块、流式限流回填 34 块、一致性 36/36；新索引回归 0.867 切流，故障查询 0.267 回滚 |
| 第25页 | 案例一：企业知识问答，检索优先怎么落地 | 混合+ReRank Recall@5 0.933、faithfulness 0.789；回答带 `[doc#section]` 引用；`doc_eval` 仅评测组可见；新增文档入库 0.09 ms、0 次重训即生效 |
| 第26页 | 案例二：只换查询端的 embedding，检索悄悄失效 | 基线 0.867 → 只换查询端 0.267（维度健康检查仍 PASS）→ 同一段落跨模型余弦 0.0007 → 冻结契约 + 全量重建 + 回归后恢复 0.867，旧索引保留 |

## 快速开始

依赖：`ai-17_完整版/requirements.txt` 需要 `jieba>=0.42.1`、`PyYAML>=6.0`。本机用 Python 3.11.15（第14课 `.venv`）并安装了 `jieba 0.42.1`。

```bash
# 1. 参考工程自带 CLI（在 ai-17_完整版 目录内执行）
cd "第18课：检索架构、指标与何时不要微调/ai-17_完整版"
python -m pip install -r requirements.txt        # 如尚未安装 jieba / PyYAML

python -m src.cli evaluate    # 生产策略 sentence(max=80) 评测 + 门禁，PASS 退出码 0
python -m src.cli compare     # 离线研究：A=fixed(45,10) vs B=sentence(45)
python -m src.cli gate        # 读 results.json 重跑门禁，模拟 CI 判定

# 2. 第23-26页实操与案例（在课程目录执行；任意目录下用绝对路径亦可）
cd "第18课：检索架构、指标与何时不要微调"
python practice23_26.py       # 30 条断言；输出四页结论与 practice_output/*.json
```

> WorkBuddy 沙箱会注入 `PYTHONPATH` sitecustomize，命令前可加 `env -u PYTHONPATH`；普通终端无需。`practice23_26.py` 内部调用 `src.cli gate` 时也会自动清除 `PYTHONPATH`。

预期输出（`evaluate`）：

```text
生产策略: sentence(max=80)
  召回  recall@5    = 0.933 (28/30)
  忠实度 faithfulness = 0.778
  门禁 recall: 0.933 >= 0.8  [PASS]
  门禁 faithfulness: 0.778 >= 0.75  [PASS]
  总判定: PASS
```

预期输出（`practice23_26.py` 末尾）：

```text
ASSERTIONS_OK: 30/30 通过；未修改 ai-17_完整版 源码，未联网、未调用外部模型
```

## 实现边界

- 课件第23页的「按标题/结构切」与「语义切分」由 `practice23_26.py` 新增：结构切按 section 成块；语义切用相邻句**词袋余弦**作相似度代理（离线无 embedding 模型）。
- 向量通道为**确定性哈希词袋向量**（jieba 词 + 中文二字切片，md5 分桶，256 维归一化），v1/v2 用不同种子模拟「同维不同坐标系」；不是真实 embedding 模型，不用于代表生产指标。
- 第25页 ReRank 为规则打分（融合分 + 问题词覆盖度），非交叉编码器/LTR；混合融合权重 0.6/0.4 为当前语料固定值。
- 第24页 CI 为本地子进程模拟（真实运行 `src.cli gate` 校验退出码与注解），未连接 GitHub Actions 运行器；蓝绿迁移为内存双索引模拟，未接真实向量库/消息队列/线上流量。
- 未覆盖：微调对照实验、查询改写、跨编码器重排、真实 pgvector 过滤（第19课）。

核对日期：2026-12-31。所有数值均为 `practice23_26.py` 与 `ai-17_完整版` CLI 本机实测，原始输出见 [`第23-26页实操与案例终端交互过程.md`](./第23-26页实操与案例终端交互过程.md)。
