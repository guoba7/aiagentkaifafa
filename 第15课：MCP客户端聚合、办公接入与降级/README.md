# 第15课：MCP客户端聚合、办公接入与降级

本学习包自包含，Python 3.11；不需要模型API Key、企业账号或办公密钥。请完整解压后打开，不要在ZIP内直接运行。

## 文件导航（点击打开，新页面）

> 以下链接均在浏览器新页面打开，可直接阅读/运行（`README.md` 本身由站点整页预览渲染）。

### 入口与教材

- [**打开学习.html**](./打开学习.html) — 学生学习入口
- [**第15课_学生教材.html**](./第15课_学生教材.html) — 48 页离线交互教材，去除讲师控制与时间标注
- [**终端交互实操文档.md**](./终端交互实操文档.md) — 按本说明实测的终端命令、真实输出、边界验证与排障速查
- [**随堂练习终端交互过程.md**](./随堂练习终端交互过程.md) — 教材第43/44/46页随堂练习：加入第三个知识库服务、数字验收与成功/停止证据链
- [**第15课_常见问题与参考回答.md**](./第15课_常见问题与参考回答.md) — 常见问题与参考回答
- [**requirements.txt**](./requirements.txt) — 直接依赖
- [**requirements-lock.txt**](./requirements-lock.txt) — 锁定本轮验证环境完整依赖
- [**安装环境.ps1**](./安装环境.ps1) — Windows 安装环境脚本
- [**启动实验.ps1**](./启动实验.ps1) — Windows 启动 JupyterLab 脚本

### 示例代码（examples/）

- [**aggregator.py**](./examples/aggregator.py) — 真实客户端聚合器
- [**contracts15.py**](./examples/contracts15.py) — 输入合同与校验
- [**dataset15.py**](./examples/dataset15.py) — 固定教学样本数据
- [**labs15.py**](./examples/labs15.py) — 实验辅助脚本
- [**orders_server.py**](./examples/orders_server.py) — 订单 MCP 服务端
- [**office_server.py**](./examples/office_server.py) — 办公 MCP 服务端
- [**kb_contract.py**](./examples/kb_contract.py) — 第43页练习：第三服务严格只读输入合同
- [**kb_server.py**](./examples/kb_server.py) — 第43页练习：第三个知识库 MCP 服务端（只读白名单）
- [**practice43.py**](./examples/practice43.py) — 第43页练习：目录预期、正例/非法/离线样本与旧测试回归
- [**acceptance44_46.py**](./examples/acceptance44_46.py) — 第44页数字验收与第46页成功/停止证据链

### 四份 Notebook（notebooks/）

- [**01_multi_server.ipynb**](./notebooks/01_multi_server.ipynb) — 两个 stdio 服务、发现、前缀路由与歧义零执行
- [**02_schema_adapter.ipynb**](./notebooks/02_schema_adapter.ipynb) — 严格输入、上游校验与金额适配
- [**03_readonly_fallback.ipynb**](./notebooks/03_readonly_fallback.ipynb) — 服务主动关闭与本地只读降级
- [**04_http_and_policies.ipynb**](./notebooks/04_http_and_policies.ipynb) — 本机 Streamable HTTP 与请求等待超时

### 验证报告（验证报告/）

- [**HTML验证.json**](./验证报告/HTML验证.json) — HTML 验证结果
- [**Notebook验证.json**](./验证报告/Notebook验证.json) — Notebook 验证结果
- [**验证说明.md**](./验证报告/验证说明.md) — 验证环境与口径说明

## 文件入口

- `打开学习.html`：学生学习入口；终端实操见 [终端交互实操文档.md](./终端交互实操文档.md)；第43/44/46页随堂练习见 [随堂练习终端交互过程.md](./随堂练习终端交互过程.md)。
- `第15课_学生教材.html`：48页离线交互教材，去除讲师控制与时间标注。
- `第15课_交互教材.html`：教师版（教师包内）。4页开场导览 + 44页90分钟主线，45分钟检查点适合休息。
- `第15课_逐页详细讲解_20261106.html`：逐页通俗讲稿（教师包内），与课件页码一一对应。
- `notebooks/`：四份独立Notebook，先预测、再执行、再看断言。
- `examples/aggregator.py`：真实客户端聚合器；`orders_server.py`与`office_server.py`：两个真实MCP服务；`kb_server.py`为第43页练习的第三个只读知识库服务。
- `验证报告/`：全新内核、独立中文空格路径运行的验证结果；教师包还含已执行Notebook。

## Windows首次安装

1. 安装Python 3.11，终端运行 `py -3.11 --version` 应成功。
2. 在解压目录右键打开PowerShell，运行 `powershell -ExecutionPolicy Bypass -File .\安装环境.ps1`。仅对这次脚本进程生效，不修改全局策略。
3. 首次安装需要联网下载依赖，脚本创建本目录 `.venv`，依赖锁定在 `requirements-lock.txt`。
4. 运行 `powershell -ExecutionPolicy Bypass -File .\启动实验.ps1`。
5. 在JupyterLab中选择 **Python (第15课 MCP)** 内核，重启内核后运行全部单元。

也可手动安装：

```powershell
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.venv\Scripts\python.exe -m ipykernel install --user --name lesson15-mcp --display-name "Python (第15课 MCP)"
.venv\Scripts\python.exe -m jupyterlab notebooks
```

不用在Notebook里反复升级已导入的包。如果装依赖或换版本，请重启内核，再从第一单元运行。

## 实验顺序与预期

| Notebook | 真实执行 | 关键预期 |
|---|---|---|
| 01_multi_server | 两个stdio服务、发现、调用 | 两个前缀路由；原名相同；裸名歧义零执行；本人订单O-101/O-102 |
| 02_schema_adapter | 严格输入、上游校验、金额适配 | 字符串整数/空白/未知身份字段拒绝；299.00元→29900分 |
| 03_readonly_fallback | 主动关闭orders、真实启动失败 | office仍正常；orders允许时走local_readonly；禁用后明确不可用 |
| 04_http_and_policies | 真实本机Streamable HTTP与请求等待超时 | office金额一致；自动关闭HTTP进程；令牌/TTL/限流另做纯策略断言 |

命令行快速运行：`.venv\Scripts\python.exe examples/aggregator.py`。

## 常见故障

- `No module named mcp`：检查首单元打印的解释器；确认在本包.venv安装，并选择第15课内核。
- 找不到examples：完整解压，使用启动脚本；或在首单元 `ROOT_OVERRIDE` 填解压根目录。
- `asyncio.run() cannot be called...`：Notebook已有事件循环，用示例中的直接`await`；命令行才用asyncio.run。
- 服务启动慢：首次Python导入可能需要数秒。本例协议等待15秒，工具调用默认5秒。若超时先检查环境、杀毒软件和解释器，不要无限重试。
- HTTP端口占用：实验自动选端口；如仍启动失败，重启内核，保留原始错误。服务只监听127.0.0.1。
- 看到ZMQ/Proactor兼容警告：Windows Jupyter可能增加selector辅助线程；若单元继续运行并通过断言，不是业务失败。
- 不能从ZIP里运行：先完整解压到可写目录；子进程与导入依赖文件结构。

## 重要实验边界

1. 数据全为固定教学数据；服务端固定t-a/u-1，只为演示范围隔离，不是生产登录系统。
2. 本课聚合器的前缀、路由、降级和业务错误码属于应用规则，不是MCP协议自动行为。
3. 订单服务与进程内只读工具共享同一固定数据；不是生产实时查询或缓存刷新系统。
4. 办公服务是本地教学接口，真实企业平台OAuth/ACL、令牌刷新和消息发送未实现。令牌/TTL/429恢复是纯策略示例。
5. 未接语言模型，不声称验证自然语言选工具准确率；未覆盖远程网络/代理/TLS或生产负载。
6. HTTP教学端点无生产认证，仅监听本机，不应直接发布到公网。

## 参考资料

- MCP官方架构：https://modelcontextprotocol.io/docs/learn/architecture
- MCP工具规范：https://modelcontextprotocol.io/specification/2025-11-25/server/tools
- 本课锁定Python SDK：https://github.com/modelcontextprotocol/python-sdk/tree/v1.28.0

核对日期：2026-11-06。Python SDK锁定1.28.0，不要求追最新接口。
