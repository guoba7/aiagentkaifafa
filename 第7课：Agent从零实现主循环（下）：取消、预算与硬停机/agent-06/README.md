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
│   ├── llm.py                  # 裸 HTTP OpenAI 兼容客户端 + 流式解析 + usage
│   ├── context.py              # 消息历史 + token 预算 + 压缩 + 检查点
│   ├── record.py               # RunRecord / StepRecord / TokenUsage：审计 + 回滚
│   ├── registry.py             # Tool 基类 + Registry + 执行（超时/错误捕获/逆操作）
│   ├── types.py                # Message / ToolCall / ToolResult / ToolOutcome / StopReason
│   ├── mock.py                 # MockLLM：离线跑通主循环
│   └── tools/
│       ├── read_file.py        # 示例工具：读文件
│       ├── write_file.py       # 示例工具：写文件（可撤销）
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

终止条件（`stop_reason`）保证闭环一定能收敛，且区分得很具体：`done` / `max_steps` / `deadline` / `llm_timeout` / `token_budget` / `context_overflow` / `llm_error` / `tool_error` / `cancelled`（软停机）/ `hard_stop`（硬停机）。

### 2. 时间墙钟

- **单调时钟**：全程 `time.monotonic()`，不用 `time.time()`，避免系统改时间导致 deadline 漂移；
- **三层时间预算**：总 `deadline` → 单次调用超时（`llm_timeout` / `tool_timeout`）→ 流式 `idle_timeout`（两次 chunk 间空闲超时）；
- **时间感知注入**：临近 deadline 时给模型注入收尾提示；
- **工具计时**：每个 `ToolResult` 带 `elapsed_ms`。

### 3. 取消与硬停机

两档停机，都走同一个线程安全的 `CancellationToken`，可被外部线程触发：

- **软停机 `agent.cancel()`**：在下一个检查点（step 之间 / 工具之间 / 流式逐 chunk）尽快收尾，返回 `stop_reason=cancelled`；
- **硬停机 `agent.hard_stop()`**：立即中断在途操作——LLM 调用 `abort()` 关闭连接、`run_shell` 子进程被 `SIGKILL`（进程组），返回 `stop_reason=hard_stop`。

纯 Python 工具（如 `read_file`）因 GIL 限制无法杀线程，硬停机对它们退化为"等当前工具返回"；`run_shell` 已改为 `Popen` + 新进程组 + 轮询式 kill，能真正强杀。

### 4. 运行记录 / token / 回滚 / 撤销

`run()` 返回结构化 `RunRecord`（可 `to_dict()` 导出 JSON 审计）：

- **token 消耗**：`record.usage` 给出全程 `prompt/completion/total` token（API 返回 usage 优先，缺失回退近似估算）；
- **逐步日志**：`record.step_records` 记录每一步的 LLM 输出、工具调用/结果、本次 token 与耗时；
- **回滚**：`record.rollback_to(step)` 逆序撤销 `step..end` 的工具副作用，返回该步前的上下文；`record.snapshot_at(step)` 取快照；
- **撤销**：`record.undo(n)` 撤销最近 n 步；`agent.run_from(ctx, task)` 从回滚后的上下文续跑。

工具副作用撤销由**可逆工具**提供：工具 `run()` 可返回 `ToolOutcome(output, undo)`，`undo` 为逆操作闭包（示例 `write_file` 记录原内容，undo 恢复）。`run_shell` 等不可逆工具 `undo=None`，回滚时跳过。

## 安全提示

- `run_shell` 工具使用 `shell=True`，是 agent 的核心能力但也存在命令注入风险，**务必在沙箱 / 容器中运行**；
- 真实模型调用会消耗 API 额度，请自行控制 `--deadline` 与 `--max-steps`。
