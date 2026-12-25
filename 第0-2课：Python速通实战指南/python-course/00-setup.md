# 00 · 环境与工具

目标：把 Python 环境装好，跑通第一个脚本，并学会用 VS Code / Cursor 的 AI 补全。

---

## 1. 安装 Python

### 检查是否已装

打开终端（macOS 用「终端」/ iTerm，Windows 用 PowerShell 或 Git Bash），输入：

```bash
python3 --version
```

- 显示 `3.9` 及以下 → 建议升级到 **3.11+**（课程内容都兼容，但新版更省心）。
- 显示 `3.11` / `3.12` / `3.13` → 直接跳过本节。

### 安装 / 升级

| 系统 | 推荐方式 |
|------|---------|
| macOS | `brew install python@3.12`（没有 Homebrew 先去 [brew.sh](https://brew.sh) 装） |
| Windows | 到 [python.org](https://www.python.org/downloads/) 下载安装包，**勾选 "Add Python to PATH"** |
| Linux | `sudo apt install python3`（一般已自带） |

装完再验证一次 `python3 --version`。

> 注意：macOS 自带的 `/usr/bin/python3` 是系统用的，别删也别改；装新版本后终端里 `python3` 会自动指向新版本（Homebrew 装的）。

---

## 2. 虚拟环境（venv）

**为什么需要？** 每个项目用独立的依赖版本，互不污染。这是 Python 项目的基本功。

```bash
# 进入课程目录
cd python-course

# 创建虚拟环境（会在当前目录生成 .venv 文件夹）
python3 -m venv .venv

# 激活（每次新开终端都要做这一步）
source .venv/bin/activate        # macOS / Linux
.venv\Scripts\activate           # Windows

# 激活成功后，命令行前面会出现 (.venv) 前缀
```

退出虚拟环境：

```bash
deactivate
```

> 判断是否激活成功：激活后输入 `which python3`，路径里应该包含 `.venv`。

---

## 3. pip 基本用法

pip 是 Python 的包管理器，用来装第三方库。

```bash
# 安装
pip install requests          # 安装某个库
pip install requests==2.32.0  # 指定版本

# 查看已装
pip list

# 卸载
pip uninstall requests

# 把当前环境所有依赖导出到文件
pip freeze > requirements.txt

# 按文件批量安装（换台机器复现环境）
pip install -r requirements.txt
```

> 国内网络慢可加镜像：`pip install requests -i https://pypi.tuna.tsinghua.edu.cn/simple`

---

## 4. 跑通第一个脚本

在 `python-course/` 下新建 `hello.py`（或直接用课程里的 `examples/hello.py`）：

```python
print("Hello, Python!")
```

运行：

```bash
python hello.py
```

看到 `Hello, Python!` 就说明环境 OK 了。

---

## 5. VS Code / Cursor 基础

1. 安装 [VS Code](https://code.visualstudio.com/) 或 [Cursor](https://cursor.com/)（Cursor 是 VS Code 的 AI 增强版，二选一即可）。
2. 打开课程目录：`code python-course` 或 `cursor python-course`。
3. 装 **Python 扩展**（微软官方，图标是 Python 图标）—— 打开任意 `.py` 文件时右下角会提示。
4. **选择解释器**：按 `Cmd/Ctrl + Shift + P` → 输入 `Python: Select Interpreter` → 选 `.venv` 里的那个。
5. **运行**：右上角 ▶ 按钮，或选中代码后 `Shift + Enter`。
6. **调试**：在行号左侧点一下打「红点」（断点），按 F5 开始调试。

### AI 补全的正确姿势（重点）

Cursor / VS Code 的 AI（Copilot / Cursor Tab）用对了能快 10 倍，用错了会拖慢你：

1. **先写意图，再让它补全**：
   ```python
   # 读取一个 json 文件，返回里面的 user 列表
   def load_users(path):
       # 光标停在这里，按 Tab 让 AI 补全
   ```
   写好函数签名 + 一行注释，AI 才能补出对的代码；空文件让它「写个程序」基本是瞎猜。

2. **小步生成，不要整段重写**：一次只让它写一个函数，别让它一次生成整个文件，错了难定位。

3. **用对话改局部代码**：选中某几行 → `Cmd/Ctrl + K`（Cursor）或 `/edit`（Claude Code），说出你要怎么改，而不是重新生成全部。

4. **读不懂让它解释**：选中代码，问「这段在做什么」，用 AI 当老师，比硬读快。

5. **永远自己跑一遍**：AI 生成的代码可能有 bug，跑通了才算数（本课程每个示例都建议你亲手跑）。

---

## 本节小结

- ✅ 环境：装好 Python 3.11+，会建/激活虚拟环境，会 pip。
- ✅ 工具：VS Code/Cursor 选好解释器，能运行和调试。
- ✅ AI 补全：先写注释再补全、小步生成、局部修改、跑通为准。

**下一节**：[01-syntax.md](01-syntax.md) 开始学语法。
