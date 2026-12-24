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
| `deadline` | 墙钟时间耗尽 |
| `context_overflow` | 上下文满了且无法再压缩 |
| `tool_error` | 工具出现不可恢复错误 |
| `aborted` | 用户/外部中断信号 |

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
Message    # role: system|user|assistant|tool
ToolCall   # id, name, arguments
ToolResult # call_id, output, error, elapsed_ms
AgentResult# content, stop_reason, steps, wall_time_ms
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
