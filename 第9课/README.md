# 第9课学生学习包：规划、逐步决策与有限重规划

面向有前后端开发经验的学生。40页、90分钟，承接第8课的工具契约、校验、权限和预算，启下第10课记忆分层与权威数据。

## 从哪里开始

- 学生打开 `第9课_学生教材.html`。学生版没有讲师提示和授课时间标签。
- HTML为单文件，可以直接双击离线打开；演示采用本地Python执行记录回放。
- 开篇三页依次回顾第8课、说明第9课目标、解释学习价值；40页均补充具体场景和决策问题。
- 每页底部“展开案例拆解与问答”包含判断依据、常见误区、传统开发经验迁移及参考回答；示例代码可按需展开。
- 代码在 `examples/planning_runtime.py`；四份实验在 `notebooks/`。
- `data/sales_demo.csv` 为模拟原始表，运行代码与Notebook已内置同源数据，不依赖CSV文件路径。

## Python与Notebook环境

本课业务代码只使用Python 3.11标准库，不需要模型密钥、Pydantic或LangChain。无需为了本课改动已有的Pydantic版本。

如果你已有Jupyter或VS Code Notebook，选择Python 3.11内核即可。每份Notebook先“重启内核”，再“运行全部”。运行时不安装依赖，不访问外网。

尚无合适内核时，在Windows终端中进入学习包目录，执行：

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m ipykernel install --user --name agent9-py311 --display-name "Python 3.11 - Agent第9课"
```

然后在已有Jupyter中选择 `Python 3.11 - Agent第9课`，或在VS Code选择该虚拟环境。不需要激活脚本，因此不依赖PowerShell执行策略。

`requirements.txt` 只安装Notebook内核，不包含Jupyter网页服务器。如果还没有任何Notebook编辑器，可以使用VS Code的Jupyter扩展；也可以自行安装JupyterLab，再用它打开文件。首次安装软件需要网络，实验运行本身不需要。

每份Notebook已经内置完整运行代码，单独复制一个 `.ipynb` 到其他文件夹也可从头运行。不要跳过“公共运行代码”单元；折叠只是减少阅读负担。

## 建议顺序

1. `01_plan_and_dependencies.ipynb`：步骤、依赖、引用、候选计划检查。
2. `02_execution_and_acceptance.ipynb`：正常执行、事实验收、权限、空结果、预算。
3. `03_partial_replanning.ipynb`：保留有效结果、替换摘要节点、限制修改范围与修复额度。
4. `04_regression_matrix.ipynb`：重复打断、注入时钟、22项边界回归。

每份都有独立练习和参考答案。课堂主要看输入、状态与结果，课后再阅读完整执行器。

也可以不使用Notebook，直接在Python 3.11下运行：

```powershell
py -3.11 examples/planning_runtime.py
py -3.11 examples/test_runtime.py
```

## 案例与预期结果

当前模拟租户 `t-a`，月份 `2026-09`，仅已支付记录。

- 有效订单：S-101、S-102、S-103。
- 3单、6件、64700分，即647.00元。
- 正常完成：4次工具执行。
- 故意生成错误摘要后，仅修复摘要：累计5次工具执行、1次重规划，保留前三步。
- 同工具与相同已解析输入无进展重复：第二次执行前打断。

金额、调用数都是这个确定性教学样例的结果，不是商业模型效果或生产性能数据。

## 重要边界

规划候选来自固定脚本，不是实时LLM；Python执行器和业务断言真实运行。本课没有对外发送、数据库写入、真实认证、模型网络调用、长期记忆或分布式持久化。

`$ref` 是本课约定的结果引用，不是JSON Schema或MCP的协议字段。候选不能修改目标、授权、允许工具、事实标准和总预算。

摘要关键结构化事实会与统计比较；这不代表程序能证明任意自由文案都真实。本地时间检查也不能中断卡住的网络调用，真实接入需要单次超时、取消和结果核实。

本课重复检测是保守的相同已解析输入检测；分页、轮询或外部状态更新时的合法重复，需要另行定义观察版本、进展和预算。

生产中的恢复还要处理快照有效性、幂等、事务、租约与版本冲突；本课不把内存修改等同于完整故障恢复系统。
