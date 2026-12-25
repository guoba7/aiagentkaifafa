# Python 速通 + 大模型 API 入门

从零到能独立写 Python 脚本、并调用大模型（DeepSeek）API 的速通课程。
**最小集、可跑通**，每个主题只讲够用的部分，配可运行示例和练习。

## 学习路线

| 顺序 | 模块 | 内容 | 预计时长 |
|------|------|------|---------|
| 0 | [00-setup.md](00-setup.md) | 安装 Python、虚拟环境、pip、第一个脚本、VS Code/Cursor 与 AI 补全 | ~15min |
| 1 | [01-syntax.md](01-syntax.md) | 变量、容器、控制流、函数、类、异步（最小集） | ~60min |
| 2 | [02-llm-api.md](02-llm-api.md) | DeepSeek API 调用、流式输出、命令行对话工具 | ~30min |

## 目录结构

```
python-course/
├── README.md              # 本文件：总览 + 学习路线
├── 00-setup.md            # 环境与工具
├── 01-syntax.md           # 语法最小集（含练习）
├── 02-llm-api.md          # DeepSeek API
├── examples/              # 可运行示例（边看边跑）
│   ├── hello.py
│   ├── 01_variables.py
│   ├── 02_containers.py
│   ├── 03_functions.py
│   ├── 04_classes.py
│   ├── 05_async.py
│   └── llm/
│       ├── chat.py        # 单次对话
│       ├── chat_stream.py # 流式输出
│       └── .env.example   # 环境变量模板
├── exercises/
│   └── answers.py         # 练习参考答案
└── requirements.txt       # 依赖清单
```

## 前置条件

- 一台电脑（macOS / Windows / Linux 均可）
- 能联网（最后调用 DeepSeek API 需要）
- 一个 [DeepSeek 开放平台](https://platform.deepseek.com/) 的 API Key（到 M2 再申请即可）

## 怎么用这套课程

1. **先看 00-setup.md**，把环境跑通，确认能 `python hello.py`。
2. **边看 01-syntax.md 边跑 examples/** 里的脚本，每学一节改一改、玩一玩。
3. **每节末尾有练习**，答案在 `exercises/answers.py`，先自己写再看答案。
4. **最后看 02-llm-api.md**，配置好 API Key，跑通第一个大模型 Hello World。

> 原则：**代码是跑出来的，不是读出来的。** 每个示例都亲手跑一遍，改一行看看报错，比看十遍文档有用。
