# Meta-Agent 项目 · 会话总结 / 设计思路 / 改动记录

> 本文档压缩了本次会话的关键决策、整体设计与全部代码改动，作为项目回顾与交接说明。

---

## 一、会话要点（压缩版）

1. **目标**：以 LangGraph 为主线，从零搭建一个 agent 系统，落地三大能力——**会话**、**自主搭建（元代理）**、**提示词优化线路**；先设计确认、再生成代码。
2. **首轮决策**（4 项）：
   - 底层 LLM：**统一抽象层**（可切换 Claude / OpenAI / 本地）
   - "自主搭建"含义：**两者结合**（元代理工厂 + 自优化）
   - 优化反馈信号：**组合**（LLM-as-Judge + 评测集 + 人工）
   - 语言：**Python**
3. **二轮补充**（用户反馈后）：方案需补 **风险漏洞分析**、**界面对话**、**第三方 SDK 接入**、**可复用**。
   - 界面：**Streamlit**
   - SDK 形态：**两者都要**（可安装 Python 库 + FastAPI HTTP 服务）
4. **环境事实**：仅系统 Python 3.9.6 → 用 `.venv` + `langgraph 0.6.11`（Python 3.9 兼容）落地。
5. **收尾**：处理完"工具调用"待办，交付 32 个测试 + 4 个示例全部通过。

---

## 二、整体设计思路

### 2.1 四层架构

```
┌──────────────────────────────────────────────────────────────┐
│ UI 层        Streamlit（对话 / 构建 / 优化 三面板）            │
├──────────────────────────────────────────────────────────────┤
│ HTTP 服务层  FastAPI（REST + SSE 流式，任意语言可调）          │
├──────────────────────────────────────────────────────────────┤
│ 公共 API 层  MetaAgent facade（chat / build / optimize）       │
├──────────────────────────────────────────────────────────────┤
│ 核心层       LangGraph 主图 + 三大模块 + provider 抽象 + 注册表│
└──────────────────────────────────────────────────────────────┘
```

### 2.2 主图流程（核心层）

```
用户输入 → 路由节点（conditional edge：chat / build_agent / optimize_prompt）
   ├─ chat            → 会话节点（有工具则 ToolNode 循环）→ END
   ├─ build_agent     → 元代理（生成 AgentSpec）→ 工厂 → 注册表 → END
   └─ optimize_prompt → 提示词优化子图（循环 + Send 扇出 + interrupt）→ END
```

### 2.3 关键设计取舍

| 主题 | 取舍 |
|---|---|
| provider 抽象 | `BaseLLMProvider` + `@register_provider` 装饰器，第三方一行注册接入；`generate_with_tools` 默认降级纯文本，第三方无需强制实现 |
| 依赖注入 | provider / registry / checkpointer / tools 通过 `build_graph` 注入，State 内只存**可序列化数据**（规避 checkpointer 序列化崩溃） |
| 元代理规格 | LLM 结构化输出 → 重试 + 降级兜底；注册表内存 + **磁盘持久化 + 线程锁** |
| 优化循环 | 三重保险：`max_iter` 硬上限 + 收敛阈值 + 候选/评测集规模可配；`Send` 扇出并行评测，按 iteration 标签区分轮次 |
| 人在环 | `interrupt` + `Command(resume)`，默认关闭（需 checkpointer） |
| 流式 | 会话节点用 `get_stream_writer` + `stream_mode="custom"`；工具调用走非流式路径 |
| 对外 SDK | facade 屏蔽 LangGraph 细节；HTTP 与 UI 共用 SqliteSaver 的 thread |

### 2.4 LangGraph 学习映射

| 概念 | 落地位置 |
|---|---|
| StateGraph + State | `state.py` / `graph.py` |
| Conditional edge | `nodes/router.py` |
| Checkpointer + thread | `memory.py` |
| ToolNode / tools_condition | `graph.py` + `nodes/tools.py` |
| 结构化输出（重试+降级） | `nodes/meta_builder.py` |
| Subgraph / 循环 / Send / interrupt | `prompt_optimizer/optimizer_graph.py` |
| stream / stream_mode="custom" | `api.py` / `server.py` / `ui/app.py` |

### 2.5 风险清单（8 项，均已在实现中缓解）

1. LLM 结构化输出不稳定 → 重试 + 降级
2. 优化循环失控 → 三重保险
3. 评分不可靠 → 组合加权 + Judge 多次取均值
4. checkpointer 序列化崩溃 → State 只存可序列化数据
5. registry 生命周期/并发 → 磁盘持久化 + 锁
6. 提示词注入 → 边界校验 + 安全 AST 求值（calculator）
7. 并行扇出成本爆炸 → 规模可配
8. 无 UI / 无对外 SDK → 补齐四层

---

## 三、改动内容（按阶段）

### Phase 0 · 脚手架 + provider 抽象
- `pyproject.toml`（可安装包、src 布局、依赖分组）
- `.env.example` / `.gitignore` / `src/meta_agent/config.py`
- `llm/base.py`（`BaseLLMProvider` + `register_provider` + `tools_to_schemas`）
- `llm/{anthropic,openai,ollama,mock}_provider.py`、`llm/factory.py`、`llm/__init__.py`

### Phase 1 · 会话
- `state.py`（`AgentState` + `add_messages` reducer）
- `memory.py`（MemorySaver / SqliteSaver 封装）
- `nodes/conversation.py`（流式会话节点）
- `graph.py`（初版主图）、`examples/01_conversation.py`

### Phase 2 · 元代理工厂
- `nodes/router.py`（意图路由 + 条件边）
- `nodes/meta_builder.py`（需求 → AgentSpec，重试+降级）
- `agents/{base_agent,factory,registry}.py`（规格 / 工厂 / 注册表）
- `examples/02_build_agent.py`

### Phase 3 · 提示词优化
- `prompt_optimizer/{mutator,evaluator,judge,human_loop,optimizer_graph,storage}.py`
- `examples/03_prompt_optimize.py`

### Phase 4 · 主图 + 公共 API + HTTP
- `graph.py`（三路条件边 + optimizer 节点）
- `api.py`（`MetaAgent` facade）、`server.py`（FastAPI + SSE）、`__init__.py`（导出）

### Phase 5 · UI
- `ui/app.py`（Streamlit 三面板 + 收敛曲线）

### Phase 6 · 测试 + 文档
- `tests/{conftest,test_router,test_registry,test_mutator,test_optimizer,test_api}.py`
- `README.md`（学习指南 + SDK 用法 + 概念映射）

### 扩展 · 工具调用（处理待办）
- `llm/base.py`（`generate_with_tools` 默认降级）
- 四个 provider 实现 function calling + ToolMessage/AIMessage 转换
- `nodes/tools.py`（`calculator` 安全 AST 求值 + `get_current_time` + `DEFAULT_TOOLS`）
- `nodes/conversation.py`（工具路径）、`graph.py`（ToolNode 循环）、`api.py`（`tools` 参数）
- `examples/04_tools.py`、`tests/test_tools.py`、README 更新

### 关键 Bug 修复
- **`SqliteSaver.from_conn_string` 返回 context manager 而非 saver**，直接返回导致 checkpointer 报错（仅 SQLite 持久化路径触发）。改为 `SqliteSaver(sqlite3.connect(...)) + setup()`，并补回归测试 `test_sqlite_checkpointer`。
- **`Send` 扇出只携带分支字段**：`_fan_out` 需把 `task / eval_set / 权重` 等评分上下文一并带入每个 `Send`。

---

## 四、验证结果

- **32 个测试全部通过**（mock provider，无需 API key）
- **4 个示例全部跑通**（会话 / 构建 / 优化 / 工具）
- HTTP SSE 实测逐 token 输出；`interrupt` → `Command(resume=4)` → `human_score=0.8` 实测通过
- Streamlit AppTest 0 异常；uvicorn / streamlit 真实启动均正常

---

## 五、后续可扩展方向

- 流式工具调用（streaming tool-call 状态机）
- 评测集语义匹配（当前 auto 分为 token 重叠）
- 子 agent 升级为完整 LangGraph 子图（当前为 prompt+model 封装）
- 优化结果做版本管理 / A/B 对比界面
