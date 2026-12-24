# 设计文档：从零实现 AI Agent 主循环

## 一、项目定位

不使用任何 agent 框架（LangChain / AutoGen / OpenAI SDK 等），手写一个**可运行的 agent 主循环**。核心交付物是 `loop` 本身，LLM 走**裸 HTTP（OpenAI 兼容协议）**，工具做成可插拔的薄层。

## 二、核心闭环（状态机）

```
IDLE ──接收用户任务──▶ LLM ──流式调用模型──▶ DECIDE
                          ▲                      │
                          │              有 tool_calls?
                          │                ┌──否──▶ 产出最终回答 → DONE
                          │                └──是──▶ EXECUTE（逐个执行工具）
                          │                              │
                          └──────── OBSERVE ◀────────────┘
                                     （结果回填 context）
```

**终止条件（闭环必须能收敛）**，每个都是显式枚举的 `stop_reason`：

| reason | 含义 |
|---|---|
| `done` | 模型返回无 tool_call 的最终文本 |
| `max_steps` | 达到最大迭代轮数（安全阀） |
| `deadline` | 总墙钟时间耗尽 |
| `llm_timeout` | 单次 LLM 调用超时 |
| `token_budget` | 全程累计输出 token 超预算 |
| `context_overflow` | 上下文满了且无法再压缩 |
| `llm_error` | LLM 调用/解析错误 |
| `tool_error` | 工具出现不可恢复错误 |
| `cancelled` | 软停机：用户/外部取消，尽快收尾 |
| `hard_stop` | 硬停机：立即强杀在途 LLM 调用与子进程工具 |

## 三、时间墙钟（重点）

这是最容易做错、也最体现「真实现」的地方：

1. **单调时钟**：全程用 `time.monotonic()`，**不用 `time.time()`** —— 后者会被 NTP / 系统改时间打乱 deadline 计算。
2. **三层时间预算**：
   - **总 deadline**：整个任务最大墙钟时长，loop 每轮用 `clock.remaining()` 做守卫；
   - **单次调用超时**：每次 LLM 调用、每个工具执行的超时；
   - **流式空闲超时（idle timeout）**：流式输出时若 N 秒无新 chunk 则中断，区分「慢但在动」和「卡死」。
3. **时间感知注入**：把 `elapsed`/`remaining` 注入上下文，让模型知道「已经跑了多久」，临近 deadline 时注入收尾提示。
4. **工具计时**：每个 `ToolResult` 带 `elapsed_ms`，供日志与模型感知。

`Clock` 结构：

```python
class Clock:
    start: float            # monotonic 起点
    deadline: float | None  # start + budget（绝对 monotonic 时间戳）
    def elapsed(self) -> float
    def remaining(self) -> float | None
    def expired(self) -> bool
```

## 四、上下文 / Token 预算

loop 无限 append 会撑爆 context，需要与墙钟正交的另一条预算线：

- 计数 token、设 `max_context` 阈值；
- 超阈值触发**压缩（compaction）**：把旧轮次总结成一条 system 注记；
- 时间紧迫时压缩可更激进（两条预算联动）。

## 五、工具系统

`ToolRegistry(name → schema + handler)`，工具定义用 JSON Schema（对齐 function calling），执行支持同步 + 超时 + 错误捕获 + 长结果截断。示例工具：`read_file`、`run_shell`；另配 **MockLLM** 供无 API key 时跑通测试。

## 六、数据结构

```python
Message      # role: system|user|assistant|tool
ToolCall     # id, name, arguments
ToolResult   # call_id, output, error, elapsed_ms, undo(逆操作闭包, 可逆工具才有)
ToolOutcome  # output + undo：可逆工具的返回结构
TokenUsage   # prompt_tokens / completion_tokens / total_tokens
StepRecord   # step + usage + content + tool_calls + tool_results + wall_time_ms
RunRecord    # task + stop_reason + content + steps + wall_time_ms + detail
             #   + usage(累计) + step_records + checkpoints + undo_actions
```

## 七、LLM 接入（裸 HTTP）

OpenAI 兼容 `/chat/completions`，手写 SSE 流式解析，不依赖 SDK。墙钟三层超时映射：

| 墙钟层 | httpx 映射 |
|---|---|
| 连接超时 | `connect` |
| 流式空闲超时 | `read`（两次 chunk 间） |
| 总 deadline | 调用前 + 逐 chunk 检查 |

## 八、扩展点

- `TokenCounter`：默认近似计数，可换成 tiktoken；
- `Summarizer`：默认折叠摘要，可换成调用 LLM 总结；
- `Hooks`：`on_step` / `on_llm` / `on_tool` 用于观测与遥测；
- `Tool`：实现 `name/description/parameters/run` 即可注册。

## 九、取消与硬停机（两档停机）

统一原语：线程安全的 `CancellationToken`（`cancel.py`），支持外部线程触发。`hard` 一旦置位不可降级（软→硬单向）。

| 停机档位 | 触发 | LLM 调用 | 工具执行 | 结果 |
|---|---|---|---|---|
| 软停机 | `agent.cancel()` | 逐 chunk 检查，下个 chunk 中断 | 执行前/后检查，跑完当前工具 | `cancelled` |
| 硬停机 | `agent.hard_stop()` | 同上 + `llm.abort()` 关闭连接 | `run_shell` 子进程进程组 `SIGKILL` | `hard_stop` |

关键实现点：

- **取消检查点**贯穿每个 await 点：step 之间、流式逐 chunk、工具执行前后；
- **子进程 kill**：`run_shell` 改为 `Popen(start_new_session=True)` + 轮询式 `os.killpg(SIGKILL)`，超时与取消都能真正杀死命令（解决 `subprocess.run(timeout)` / 线程池无法杀线程的旧缺陷）；
- **纯 Python 工具（如 `read_file`）** 因 GIL 无法杀线程，硬停机退化为"等当前工具返回"，文档标注此限制；工具可选声明 `accepts_timeout` / `accepts_cancel` 自管理生命周期；
- **LLM 错误显式化**：`llm_timeout` / `llm_error` / `deadline` 由循环捕获 `LLMTimeoutError` / `LLMError` 后映射，不再裸抛导致主循环崩溃。

预算线与停机原因正交：`Budget` 新增 `llm_timeout`（单次调用总超时）与 `max_total_tokens`（全程累计输出 token），各自触发独立的 `stop_reason`。`RunRecord` 新增 `detail` 字段记录人类可读停止细节（哪个工具/哪类错误/在哪一步触发）。

## 十、运行记录 / token / 回滚 / 撤销

`run()` 返回结构化 `RunRecord`（`record.py`），统一承载四类能力：

1. **token 消耗**：`TokenUsage`（prompt/completion/total）。`LLMResponse.usage` 优先取 API `usage`，缺失时回退近似估算（`estimate_prompt_tokens` / `estimate_completion_tokens`）；主循环累计到 `RunRecord.usage`。
2. **任务日志**：`StepRecord` 逐步记录 LLM 输出、工具调用/结果、本次 token、耗时；`RunRecord.to_dict()` 导出可 JSON 序列化的审计日志（undo 闭包与消息快照不参与序列化）。
3. **回滚**：`Context.checkpoint()` 每步前快照消息历史，存入 `RunRecord.checkpoints`（index 0 = 初始）；`rollback_to(step)` 逆序撤销 `step..end` 工具副作用并返回该步前上下文。
4. **撤销**：`undo(n)` 撤销最近 n 步；`Agent.run_from(ctx, task)` 从回滚上下文续跑。

**可逆工具**：`run()` 可返回 `ToolOutcome(output, undo)`，`undo` 为逆操作闭包；`registry` 归一化并把 `undo` 挂到 `ToolResult`，主循环按步收集到 `undo_actions`。示例 `write_file` 记录原内容、undo 恢复；`run_shell` 等副作用不可逆的工具 `undo=None`，回滚时跳过。回滚幂等：已撤销的逆操作从 `undo_actions` 移除。
