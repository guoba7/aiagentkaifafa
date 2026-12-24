# 第 8 课 · 学生学习包

## 开始学习

1. 先把整个压缩包解压到一个文件夹，不要在压缩包内直接打开教材。
2. 双击 `第8课_学生教材.html`，用 Edge 或 Chrome 阅读。40 页教材可以离线使用，不需要启动服务器。
3. 底部按钮或左右方向键翻页，左侧目录跳转章节。R 切换连续阅读，F 全屏；顶部可切换深浅主题或减少动效。
4. 点击“延伸阅读”查看案例和思考题，展开答案后可自测。网页里的流程、校验和成本互动是教学模拟；真实 Python 行为以 Notebook 为准。

## Python 实验（Python 3.11）

四份 Notebook 都已内置运行代码，不要求从特定目录启动，也不需要模型密钥或调用模型服务。
建议建立独立环境，避免与其他项目的依赖混用。在本文件夹打开 PowerShell，依次执行：

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m ipykernel install --user --name python311-agent8-student --display-name "Python 3.11 · Agent 第 8 课（学生）"
```

首次安装需要联网。在 VS Code 或已有的 Jupyter Notebook / JupyterLab 中打开实验，选择 **Python 3.11 · Agent 第 8 课（学生）** 内核，从头“运行全部”。本包不包含 Jupyter 网页服务器，使用 VS Code 时需安装 Python 与 Jupyter 扩展。

| Notebook | 学习内容 |
| --- | --- |
| 01_schema_basics.ipynb | Pydantic、严格模式、默认值、Schema 与跨字段校验 |
| 02_validation_gateway.ipynb | 工具关口、结构化错误、有限重填与停止条件 |
| 03_identity_and_scope.ipynb | 可信身份、数据范围、越权拦截与知识库练习 |
| 04_langchain_adapter.ipynb | LangChain 工具适配、args_schema 与业务权限 |

第 04 份最前面的“第 0 步”会检查当前内核，只补装缺失的依赖，复用现有兼容的 Pydantic v2。
若提示内存版本与已安装版本不同，请点击 **Kernel → Restart & Run All（重启并运行全部）**，无需重复安装。
出现“本单元暂未执行”时，先按第 0 步提示解决环境问题；这不代表实验已经通过。

前三份若单独下载且缺少 Pydantic，可在当前 Notebook 的新单元执行 `%pip install pydantic==2.14.1`，再重启内核运行全部。
`examples/course_runtime.py` 是独立可查看、可运行的配套源码，Notebook 自身不依赖这个文件的位置。

## 文件说明

- `第8课_学生教材.html`：学习入口，包含互动、练习、答案和 Notebook 下载链接。
- `notebooks/`：四份 Python 3.11 实验，发放时清空了运行记录，请自行从头执行。
- `examples/course_runtime.py`：本课共用模型、模拟订单与工具关口源码。
- `requirements.txt`：独立实验环境使用的固定依赖版本。

本包使用模拟订单，不连接真实业务。HTML 与已安装依赖后的实验均可离线运行；安装依赖和访问官方文档需要网络。
