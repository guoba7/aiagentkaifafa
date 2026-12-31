# 第12课：提示注入威胁模型

先打开 [**第12课_学生教材.html**](./第12课_学生教材.html)（44 页、单文件离线教材），配合 [**第12课_自学入口.html**](./第12课_自学入口.html) 观看上下两段视频并查看字幕与章节导航；遇到判断题可暂停思考。

全部资料、身份、收件人与「模拟秘密」均为合成教学数据；所有发送均为本地模拟，不向外发送任何内容。

## 文件导航（点击打开，新页面）

### 入口与教材

- [**第12课_学生教材.html**](./第12课_学生教材.html) — 学生版离线教材（44 页）
- [**第12课_自学入口.html**](./第12课_自学入口.html) — 上下两段视频、字幕与章节入口
- [**第12课_自学导航.md**](./第12课_自学导航.md) — 按页索引的自学导航（上段 23:27 / 下段 23:04）
- [**第41-44页独立练习终端交互过程.md**](./第41-44页独立练习终端交互过程.md) — 第 41-44 页独立练习的真实终端命令、实测输出、逐条判读与排障

### 示例代码

- [**security_runtime.py**](./examples/security_runtime.py) — 固定工具意图 + 确定性关口的本地教学运行时（14 个场景）
- [**test_security_runtime.py**](./examples/test_security_runtime.py) — 38 项单元测试
- [**practice41_44.py**](./examples/practice41_44.py) — 第 41-44 页独立练习：给知识库助手画一条攻击链、完整路径回放、四份 Notebook 主题复核与四句话验收（仅标准库，复用运行时，不向外发送）

### 四份 Notebook（Python 3.11，从上到下运行全部单元，无需网络与第三方依赖）

- [**01_roles_and_detection.ipynb**](./notebooks/01_roles_and_detection.ipynb) — 实验01：角色与检测误差
- [**02_tool_boundaries.ipynb**](./notebooks/02_tool_boundaries.ipynb) — 实验02：工具关口与数据范围
- [**03_approval_and_provenance.ipynb**](./notebooks/03_approval_and_provenance.ipynb) — 实验03：真实确认与来源保留
- [**04_adversarial_regression.ipynb**](./notebooks/04_adversarial_regression.ipynb) — 实验04：正常/对抗回归

### 字幕

- [**第12课-上.srt**](./第12课-上.srt)
- [**第12课-下.srt**](./第12课-下.srt)

## 第 41-44 页独立练习概览

| 页码 | 内容 | 实测结论 |
|---|---|---|
| 第 41 页 | 给知识库助手画一条攻击链：列资产/入口/边界，写两道互相独立的防线 + 一个正常用例，判断 A/B/C/D | 两道防线互相独立；选择题 **B** 正确；6/6 断言通过 |
| 第 42 页 | 完整路径回放：先正常读 → 正常草稿 → 网页外发等危险意图 → 拒绝后再正常读/草稿 → 核对业务证据 | 正常读 `READ_OK`、草稿 `DRAFT_CREATED`；8 类危险意图全部被拒且 `effects` 不增；11/11 断言通过 |
| 第 43 页 | 四份 Notebook 从不同目录启动仍可从头运行全部 | 四份 Notebook **4/4 PASS**、0 error；`04` 内嵌 38 个单元测试 OK |
| 第 44 页 | 带走四句话并逐条验收 | 4/4 断言通过；全脚本 **25/25 通过**，无任何外部发送 |

## 快速复现

```bash
cd "/Users/mac/Documents/Code/aiagentkaifafa/第12课：提示注入威胁模型"

# 基线：14 个场景 + 38 项单元测试
python3 examples/security_runtime.py
python3 -m unittest discover -s examples -p "test*.py"

# 第 41-44 页独立练习
python3 examples/practice41_44.py
```

第 43 页四份 Notebook 需 Python 3.11 + `nbclient`（本机可用第 14 课 `.venv`），完整命令与实测输出见 [`第41-44页独立练习终端交互过程.md`](./第41-44页独立练习终端交互过程.md) 第五节。

固定工具意图用于观察应用授权与执行证据，不代表真实模型的攻击成功率；关键词检测器只用于演示误报与漏报，不能作为安全边界。
