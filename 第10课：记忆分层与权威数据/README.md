# 第10课：记忆分层与权威数据

这节承接第8课的工具边界、第9课的规划与执行，解决跨轮次信息怎样保存、取回和使用。向第11课的上下文压缩与预算过渡。

## 开始学习

1. 先解压整个文件夹，再双击 `第10课_学生教材.html`。
2. 支持目录、左右键、连续阅读、浅色/深色与减少动态；演示页可用“聚焦演示”暂时收起文字，讲完再返回完整页。
3. 每页下方有案例、判断和追问；“展开案例与经验”中有原因、误区和与传统开发的联系。
4. 按顺序用Jupyter / VS Code打开4份Notebook，先预测，再“重启内核→运行全部”；运行结果参考见 `实验运行结果参考.md`。
5. 复习时看 `第10课_常见问题与参考回答.md`。

HTML本身为单文件，可离线使用，无CDN、无字体下载。链接到配套Notebook、代码及说明时需要保留相对目录。官方延伸阅读链接需要联网。

## 实验环境

Python **3.11**；运行逻辑只用标准库与Python自带SQLite，不调用大模型，不需要API Key、LangChain或Pydantic。
本课聚焦记忆生命周期与权威数据，不重复第8课的Pydantic安装和LangChain适配。

已在可用的Jupyter/VS Code中选择Python3.11内核的同学，可以直接运行Notebook。每份Notebook都内嵌相同公共运行代码，不依赖启动目录，不会自动执行pip或修改内核。
如果尚未有内核，可在自己的终端创建环境：

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m ipykernel install --user --name lesson10-py311 --display-name "Python 3.11 (Lesson 10)"
```

然后在已有Jupyter / VS Code中选择 `Python 3.11 (Lesson 10)`。Notebook不是普通网页，应由Jupyter或VS Code打开。
如果只想验证Python代码，无需安装任何第三方包：

```powershell
py -3.11 examples/test_memory_runtime.py
```

## Notebook顺序

| 文件 | 学习重点 | 可观察结果 |
|---|---|---|
| 01_memory_layers.ipynb | 分层、完整范围键、持久化 | 两任务隔离；摘要恢复；偏好跨会话但不跨用户 |
| 02_authority_and_freshness.ipynb | 历史与当前、撤权、不可用 | 余额80000分；撤权不读业务数据；失联不拿历史兜底 |
| 03_artifact_retrieval.ipynb | 原文外置、范围、分页、完整性 | 240字符窗口；跨用户/会话拒绝；原文损坏拒绝 |
| 04_preferences_and_context.ipynb | 确认、乐观锁、临时覆盖、删除、装配 | 未确认不写；旧版本不能覆盖；本轮详细不改永久简洁 |

每份按“重启内核 → 运行全部”执行，公共实现可以保持折叠。实验先预测，再运行，再看断言。参考答案在练习后。
实验04末尾包含30项程序边界测试。输出没有错误不等于已证明真实大模型的语义正确率。

## 案例与边界

- 全部身份、订单和金额为教学数据，SQLite只是本地模拟的业务权威源。
- 第9课销售统计647.00元，与本课账户余额1000.00→800.00元是不同指标；不互相推算。订单退款与账户另有交易是独立模拟变化，不表示退款导致余额减少。
- 网页交互回放实际Python结果；页面按钮不会查询生产数据、执行Python或调用大模型。
- “三层”是本课按责任划分，不宣称是LangChain规定的三种表。文件持久化不代表永久有效。
- AuthContext代表可信服务端已认证的身份。不能把自然语言中的tenant、source或confirmed字段直接当作真实身份或用户确认。
- 敏感字段/样式检测是有限示例，不替代完整DLP；结构标记不单独解决提示注入。第12课再系统讨论注入。
- 定位符只定位；校验值只检查相同原文的完整性；版本和观察时间用于判断适用性。三者互不替代。
- 字符窗口与字符预算只用于演示，不等于token或计费数量。第11课处理压缩和预算。

## 主要文件

`examples/opening_balance_demo.py` 是第一页的独立入门示例：用字典模拟业务库、copy模拟快照，只讲1000→800与旧副本不自动更新。可直接用Python3.11运行，不需要其他文件。
`examples/memory_runtime.py` 是后续共用实现，`examples/test_memory_runtime.py` 是30项边界测试，`data/tool_result_demo.json` 是合成原文示例。Notebook已有内嵌实现，修改独立py文件不会自动改写Notebook内的副本。
重复运行实验时先重启内核；除持久化演示外均使用内存数据库。临时数据库实验会关闭连接并自动清理，不会触碰其他课程数据。

## 官方延伸阅读（2026-10-28核对）

- https://docs.langchain.com/oss/python/concepts/memory
- https://docs.langchain.com/oss/python/langgraph/add-memory
- https://docs.langchain.com/oss/python/langchain/long-term-memory

这些页面用于了解框架的范围划分和存储能力；本课的分层、案例和验收规则是教学设计，不是框架自动提供的业务保证。
