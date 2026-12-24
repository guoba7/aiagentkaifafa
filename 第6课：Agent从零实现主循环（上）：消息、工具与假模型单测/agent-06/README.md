# agent-loop

从零实现一个 **AI Agent 主循环**（不使用任何 agent 框架，LLM 走裸 HTTP）。核心交付物是 `loop` 本身，重点演示两个核心要点：**核心闭环**与**时间墙钟**。

详细设计见 [`DESIGN.md`](./DESIGN.md)。

## 目录结构

```
agent-loop/
├── pyproject.toml              # 项目配置（唯一运行时依赖：httpx）
├── src/agent/
│   ├── loop.py                 # ★ 主循环状态机（核心闭环）
│   ├── clock.py                # ★ 时间墙钟：deadline / timeout / idle
│   ├── llm.py                  # 裸 HTTP OpenAI 兼容客户端 + 流式解析
│   ├── context.py              # 消息历史 + token 预算 + 压缩
│   ├── registry.py             # Tool 基类 + Registry + 执行（超时/错误捕获）
│   ├── types.py                # Message / ToolCall / ToolResult / AgentResult
│   ├── mock.py                 # MockLLM：离线跑通主循环
│   └── tools/
│       ├── read_file.py        # 示例工具：读文件
│       └── run_shell.py        # 示例工具：执行 shell（注意沙箱）
├── examples/run_agent.py       # 可运行示例（--mock 或真实模型）
├── tests/                      # test_clock.py / test_loop.py
├── DESIGN.md                   # 设计文档
└── README.md
```

## 快速开始

### 1. 安装依赖

```bash
# 建议使用虚拟环境
python3 -m venv .venv
source .venv/bin/activate

# 以可编辑模式安装（含 dev 依赖：pytest）
pip install -e ".[dev]"
```

### 2. 离线跑通（无需 API key）

```bash
# 用 MockLLM 跑完整主循环，演示「工具调用 → 工具错误 → 最终回答」
python examples/run_agent.py --mock
```

### 3. 接真实模型（任意 OpenAI 兼容端点）

```bash
OPENAI_BASE_URL=https://api.openai.com/v1 \
OPENAI_API_KEY=sk-xxx \
python examples/run_agent.py --task "读取 README.md 并总结" --model gpt-4o-mini
```

也可指向本地模型（vLLM / Ollama 等）：

```bash
OPENAI_BASE_URL=http://localhost:8000/v1 \
OPENAI_API_KEY=not-needed \
python examples/run_agent.py --task "..." --model your-local-model
```

### 4. 运行测试

```bash
pytest -v
```

## 常用参数

| 参数 | 说明 | 默认 |
|---|---|---|
| `--task` | 用户任务 | 读取 README.md 并总结 |
| `--mock` | 使用 MockLLM 离线运行 | 关闭 |
| `--model` | 模型名（或 `MODEL` 环境变量） | `gpt-4o-mini` |
| `--deadline` | 总墙钟 deadline（秒） | 120 |
| `--max-steps` | 最大迭代轮数 | 10 |
| `--no-shell` | 不注册 `run_shell` 工具 | 关闭 |

## 核心概念

### 1. 核心闭环（状态机）

```
IDLE ──任务──▶ LLM ──流式调用──▶ DECIDE
                  ▲                 │
                  │          有 tool_calls?
                  │            ├─否─▶ 最终回答 → DONE
                  │            └─是─▶ EXECUTE（逐个执行工具）
                  │                      │
                  └──── OBSERVE ◀────────┘（结果回填 context）
```

终止条件（`stop_reason`）保证闭环一定能收敛：`done` / `max_steps` / `deadline` / `context_overflow` / `tool_error` / `aborted`。

### 2. 时间墙钟

- **单调时钟**：全程 `time.monotonic()`，不用 `time.time()`，避免系统改时间导致 deadline 漂移；
- **三层时间预算**：总 `deadline` → 单次调用超时 → 流式 `idle_timeout`（两次 chunk 间空闲超时）；
- **时间感知注入**：临近 deadline 时给模型注入收尾提示；
- **工具计时**：每个 `ToolResult` 带 `elapsed_ms`。

## 安全提示

- `run_shell` 工具使用 `shell=True`，是 agent 的核心能力但也存在命令注入风险，**务必在沙箱 / 容器中运行**；
- 真实模型调用会消耗 API 额度，请自行控制 `--deadline` 与 `--max-steps`。
