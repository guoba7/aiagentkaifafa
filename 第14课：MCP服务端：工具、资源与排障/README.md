# 第14课：MCP服务端——工具、资源与排障

适合已做过前后端开发、了解Python函数和async/await的同学。无模型API Key，无云账号；所有数据均为固定教学样本。

## 文件导航（点击打开，新页面）

> 以下链接均在浏览器新页面打开，可直接阅读/运行（`README.md` 本身由站点整页预览渲染）。

### 入口与教材

- [**打开学习.html**](./打开学习.html) — 学生课件入口，按顺序做四份 Notebook
- [**第14课_学生教材.html**](./第14课_学生教材.html) — 学生版教材（44 页、90 分钟教学主线）
- [**终端交互实操文档.md**](./终端交互实操文档.md) — 按本说明实测的终端命令、真实输出、边界验证与排障速查
- [**requirements.txt**](./requirements.txt) — 直接依赖
- [**requirements-lock.txt**](./requirements-lock.txt) — 锁定本轮验证环境完整依赖（Windows 实测；macOS 亦可用）
- [**安装环境.ps1**](./安装环境.ps1) — Windows 安装环境脚本（macOS 见下方「macOS 安装与运行」）
- [**启动实验.ps1**](./启动实验.ps1) — Windows 启动 JupyterLab 脚本（macOS 见下方「macOS 安装与运行」）

### 数据（data/）

- [**orders.sqlite3**](./data/orders.sqlite3) — 教学样本数据库（订单数据）

### 示例代码（examples/）

- [**client.py**](./examples/client.py) — stdio 客户端示例
- [**labs.py**](./examples/labs.py) — 实验辅助脚本
- [**make_host_config.py**](./examples/make_host_config.py) — 生成本机 mcp-config.local.json
- [**prepare_data.py**](./examples/prepare_data.py) — 准备数据脚本
- [**server.py**](./examples/server.py) — MCP 服务端示例

### 四份 Notebook（notebooks/）

- [**01_discovery_and_schema.ipynb**](./notebooks/01_discovery_and_schema.ipynb) — 初始化、发现、description、inputSchema 与资源模板
- [**02_tools_and_boundaries.ipynb**](./notebooks/02_tools_and_boundaries.ipynb) — 两个工具的正常调用、范围隔离、截断、枚举等
- [**03_resources_and_paths.ipynb**](./notebooks/03_resources_and_paths.ipynb) — 协议资源读取、目录穿越与编码穿越、大文件限制、数据库只读
- [**04_http_transport.ipynb**](./notebooks/04_http_transport.ipynb) — 真实 Streamable HTTP 调用，与 stdio 结果对照

### 工作区（workspace/）

- [**session-demo/course.txt**](./workspace/session-demo/course.txt) — 当前会话工作根中的教学说明

### 验证报告（验证报告/）

- [**browser-verification.json**](./验证报告/browser-verification.json) — 浏览器验证结果
- [**notebook-verification.json**](./验证报告/notebook-verification.json) — Notebook 验证结果

## 先打开什么

- 学生：双击「打开学习.html」，进入学生课件，再按顺序做四份 Notebook。
- 终端实操：打开「终端交互实操文档.md」，按阶段复制命令完成环境安装、stdio/HTTP 真实调用、边界验证、四份 Notebook 验收与排障。
- 教师：「第14课_交互教材.html」用于投屏，「第14课_逐页详细讲解_20261102.html」用于备课或旁屏提词。（注：这两个文件在本目录当前版本中未收录，可用文件见上方「文件导航」。）
- 44页、90分钟教学主线。第22页后休息5—10分钟，休息不计入90分钟。详细版为扩展讲法，不必逐字读完。

## 安装与运行（Windows / macOS）

### Windows 安装与运行

1. 完整解压到本地文件夹；不要从ZIP内打开Notebook，不要只复制ipynb。
2. 安装 Python 3.11，终端检查 `py -3.11 --version`。

   **安装 Python 3.11（Windows）**：
   - 官网下载 3.11.x 安装包：https://www.python.org/downloads/（安装时勾选「Add python.exe to PATH」）
   - 或用 winget：`winget install Python.Python.3.11`
   - 验证：打开 PowerShell 输入 `py -3.11 --version`，应输出 `Python 3.11.x`

3. 在教材目录打开PowerShell，运行 `powershell -NoProfile -ExecutionPolicy Bypass -File .\安装环境.ps1`。此参数只用于本次脚本，不修改系统永久策略。首次安装需要联网。
4. 运行 `powershell -NoProfile -ExecutionPolicy Bypass -File .\启动实验.ps1`，进入JupyterLab。
5. 选择「Python 3.11 (Lesson14 MCP)」内核，先重启内核，再运行全部单元格。

Windows 手动安装（已有环境也推荐新建，避免污染其他课程）：

```powershell
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.venv\Scripts\python.exe -m ipykernel install --user --name lesson14-mcp --display-name "Python 3.11 (Lesson14 MCP)"
.venv\Scripts\python.exe -m jupyterlab notebooks
```

### macOS 安装与运行

macOS 需要 Python 3.11（可通过 Homebrew 安装，或使用系统自带的 `python3` 但需确认版本 ≥3.11）。以下命令均在**教材目录**（含 `examples/`、`data/`、`notebooks/`、`workspace/` 的目录）内执行，虚拟环境用 `.venv/bin/` 下的解释器。

**安装 Python 3.11（macOS，Homebrew）：**

```bash
# 1) 安装 Homebrew（若未安装）：https://brew.sh 或
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# 2) 安装 Python 3.11
brew install python@3.11

# 3) 验证（若命令是 python3.11）
python3.11 --version   # 应输出 Python 3.11.x
# 若提示 command not found，把 Homebrew 的 bin 加入 PATH 后重试：
#   echo 'export PATH="/opt/homebrew/opt/python@3.11/bin:$PATH"' >> ~/.zshrc && source ~/.zshrc
```

1. 检查 Python 版本（3.11 或更高）：
   ```bash
   python3.11 --version   # 若提示 command not found，改用 python3 --version 并确认 ≥3.11
   ```

2. 创建虚拟环境（首次）：
   ```bash
   python3.11 -m venv .venv
   ```
   > 若系统只有 `python3` 且版本 ≥3.11，用 `python3 -m venv .venv`。

3. 安装依赖（建议用 `requirements-lock.txt` 锁定版本，保证与课件一致）：
   ```bash
   .venv/bin/python -m pip install -r requirements-lock.txt
   ```
   > 首次安装需联网；`requirements-lock.txt` 中 `pywin32`、`pywinpty` 带 `sys_platform == "win32"` 条件，macOS 会自动跳过；若个别包安装仍有平台限制，可退回 `requirements.txt`（直接依赖，官方 SDK 版本一致）。

4. 注册 Jupyter 内核（一次性）：
   ```bash
   .venv/bin/python -m ipykernel install --user --name lesson14-mcp --display-name "Python 3.11 (Lesson14 MCP)"
   ```

5. 启动 JupyterLab（打开 `notebooks/` 下的四份 Notebook）：
   ```bash
   .venv/bin/python -m jupyterlab notebooks
   ```
   在 JupyterLab 中依次打开 `notebooks/01_discovery_and_schema.ipynb` ~ `04_http_transport.ipynb`，选择「Python 3.11 (Lesson14 MCP)」内核，先重启内核，再运行全部单元格。

macOS 手动安装（推荐新建环境，避免污染其他课程）：

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements-lock.txt
.venv/bin/python -m ipykernel install --user --name lesson14-mcp --display-name "Python 3.11 (Lesson14 MCP)"
.venv/bin/python -m jupyterlab notebooks
```

> 本轮课件实测平台为 Windows/Python 3.11；macOS 步骤为通用做法（`python3.11` + `.venv/bin/` 解释器），若个别包安装有平台差异，以 `requirements.txt` 直接依赖为准。

## 不开Notebook也可以真实调用

Windows（PowerShell）：

```powershell
.venv\Scripts\python.exe examples/prepare_data.py
.venv\Scripts\python.exe examples/client.py
```

macOS（Terminal）：

```bash
.venv/bin/python examples/prepare_data.py
.venv/bin/python examples/client.py
```

以上命令通过stdio自动启动子进程、握手、发现、调用和退出，不需要另开server。直接运行server后无输出，可能是在等待协议输入。

如需接入自己的桌面AI宿主，先运行 `examples/make_host_config.py` 生成本机绝对路径配置 `mcp-config.local.json`（Windows：`.venv\Scripts\python.exe examples/make_host_config.py`；macOS：`.venv/bin/python examples/make_host_config.py`）。仅适用于支持mcpServers/stdio结构的宿主，请按具体产品设置导入；不会自动修改你的宿主配置。其他宿主的字段可能不同，不应直接照搬。模型是否选对工具仍需另测。

本地HTTP：

Windows（终端1/终端2）：

```powershell
# 终端1，保持运行；Ctrl+C退出
.venv\Scripts\python.exe examples/server.py --transport streamable-http --port 8765
# 终端2
.venv\Scripts\python.exe examples/client.py --transport http --url http://127.0.0.1:8765/mcp
```

macOS（两个终端窗口）：

```bash
# 终端1，保持运行；Ctrl+C退出
.venv/bin/python examples/server.py --transport streamable-http --port 8765
# 终端2
.venv/bin/python examples/client.py --transport http --url http://127.0.0.1:8765/mcp
```

Notebook04会自动选择空闲端口并清理进程，不需要手动操作上述终端。示例HTTP客户端只连localhost，并只为本机连接禁用环境代理，不修改系统代理。

## 两个工具与资源

| 能力 | 输入 | 预期 |
|---|---|---|
| search_orders | keyword=耳机，status=paid，limit=2 | O-101、O-102；truncated=true |
| summarize_orders | status=paid | order_count=3，total_cents=55700，即557元 |
| workspace://notes/course.txt | read_resource | 当前会话工作根中的教学说明 |

工具只查t-a/u-1，不返回O-201、O-301。数据库只读连接池大小2，池等待500ms，SQLite协作执行截止100ms，客户端请求截止8秒；均为教学配置，不是生产建议值。

## 四份Notebook

01：初始化、发现、description、inputSchema与资源模板。
02：两个工具的正常调用、范围隔离、截断、枚举、严格整数、空白、缺字段、未知工具、空集、LIKE字面处理。
03：协议资源读取、目录穿越与编码穿越、大文件限制、数据库只读、SQL截止和池等待。
04：真实Streamable HTTP调用，与stdio结果对照，finally结束临时服务进程。

HTML里的交互是教学回放，不会启动Python；Notebook才执行真实SDK通信。没有接语言模型，所以不能用本轮结果证明模型能正确选择工具、理解所有需求或抵御所有提示注入。

## 常见故障

- `No module named mcp`：打印 `sys.executable`，在该环境安装依赖；不要在另一个Python中重复安装。
- 内核版本不对：选择Lesson14 MCP；不在运行中的内核自动升级再继续导入。
- 找不到教材根：完整解压，保留examples/data/workspace/notebooks；初始化格可显式填写LESSON_ROOT。
- `asyncio.run() cannot be called...`：Notebook用顶层await，命令行才用asyncio.run。
- stdio `fileno`：本版客户端已为Jupyter子进程日志提供真实临时文件，不直接传OutStream。
- HTTP连不上：核对127.0.0.1、端口、/mcp、服务进程和传输；本例已处理localhost代理干扰。
- 端口占用：改服务器端口时同步修改客户端URL，或使用Notebook04自动端口。
- 校验错误：limit要整数1—10；status取paid/pending/cancelled；keyword不能全空白。
- 越界资源拒绝：预期安全结果，不应把工作根扩大到整块硬盘。
- macOS：`command not found: python3.11` → 安装 `python@3.11`（`brew install python@3.11`）或改用 `python3 --version` 确认 ≥3.11；`.venv/bin/python` 权限 → 用 `chmod +x .venv/bin/python` 或用 `.venv/bin/python` 直接调用；若 `.venv` 未激活，用 `.venv/bin/python -m ...` 而非 `python -m ...`。
- macOS：`pip install` 因证书/网络报错 → 用 `.venv/bin/python -m pip install --trusted-host pypi.org --trusted-host files.pythonhosted.org -r requirements-lock.txt`，或在系统设置中允许终端访问网络。

## 部署边界

本课是本机单用户固定教学身份，不能直接改0.0.0.0当作多人服务。公网或企业远程接入需认证、主体映射、权限和Origin等策略；模型传tenant_id不能充当登录态。只读查询和有限资源读取无付款、删除、外发行为。

SDK选择：官方Python SDK `mcp==1.28.0`，使用该版本的 `mcp.server.fastmcp`，不是另装第三方`fastmcp`包；这是明确锁定的教学版本，不声称为最新版本。简短requirements.txt列直接依赖；requirements-lock.txt锁定本轮验证环境完整依赖（Windows）。

官方来源（2026-11-02核对）：

- 架构：https://modelcontextprotocol.io/specification/2025-11-25/architecture
- 生命周期：https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle
- Tools：https://modelcontextprotocol.io/specification/2025-11-25/server/tools
- Resources：https://modelcontextprotocol.io/specification/2025-11-25/server/resources
- Transports：https://modelcontextprotocol.io/specification/2025-11-25/basic/transports
- SDK锁定版本：https://github.com/modelcontextprotocol/python-sdk/tree/v1.28.0
