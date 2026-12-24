# Meta-Agent（LangGraph 学习项目）

一个以 **LangGraph** 为主线的 agent 系统，同时是一份可运行的 LangGraph 学习教程。
围绕三大能力构建：**会话**、**自主搭建**（元代理工厂）、**提示词优化线路**。

- 统一 provider 抽象层（可切换 DeepSeek / Claude / OpenAI / 本地 Ollama，第三方可插件接入）
- 对外两种 SDK 形态：可安装 **Python 库** + **FastAPI HTTP 服务**
- **Streamlit** 界面对话 + 优化可视化

---

## 快速开始

```bash
# 1. 创建虚拟环境并安装
python3 -m venv .venv
.venv/bin/pip install -e .

# 2. 配置 provider（默认 deepseek，需 DEEPSEEK_API_KEY）
cp .env.example .env
#   编辑 .env：填入 DEEPSEEK_API_KEY（其余 provider 可改 META_AGENT_PROVIDER=mock/ollama/openai/anthropic）

# 3. 跑示例
.venv/bin/python examples/01_conversation.py
.venv/bin/python examples/02_build_agent.py
.venv/bin/python examples/03_prompt_optimize.py
.venv/bin/python examples/04_tools.py

# 4. 界面
.venv/bin/streamlit run ui/app.py

# 5. HTTP 服务
.venv/bin/uvicorn meta_agent.server:app --reload

# 6. 测试
.venv/bin/python -m pytest
```

> 默认 `deepseek` 用真实模型自动回复（需 `DEEPSEEK_API_KEY`）；
> 测试与离线演示用 `mock`（无需 key），换模型只改 `.env`，零代码切换。

---

## 四层架构

```
┌──────────────────────────────────────────────────────────────┐
│ UI 层        Streamlit（对话 / 构建 / 优化三面板）             │
├──────────────────────────────────────────────────────────────┤
│ HTTP 服务层  FastAPI（REST + SSE 流式）                       │
├──────────────────────────────────────────────────────────────┤
│ 公共 API 层  MetaAgent facade（chat / build_agent / optimize）│
├──────────────────────────────────────────────────────────────┤
│ 核心层       LangGraph 主图 + 三大模块 + provider 抽象 + 注册表│
└──────────────────────────────────────────────────────────────┘
```

核心层图内流程：

```
用户输入 → 路由节点（conditional edge）
   ├─ chat            → 会话节点（LLM + 流式）→ END
   ├─ build_agent     → 元代理（生成 AgentSpec）→ 工厂 → 注册表 → END
   └─ optimize_prompt → 提示词优化子图（循环）→ END
```

---

## LangGraph 学习映射表

| LangGraph 概念 | 落地位置 | 示例 |
|---|---|---|
| StateGraph + State | `state.py` / `graph.py` | 主图 |
| Node / Edge | `nodes/*` | 会话、路由、元代理 |
| Conditional edge | `nodes/router.py` | 意图路由 |
| Checkpointer + thread | `memory.py` | 多轮记忆 / 恢复 |
| ToolNode / tools_condition | `graph.py` + `nodes/tools.py` | 工具调用循环 |
| 结构化输出（重试+降级） | `nodes/meta_builder.py` | 生成 AgentSpec |
| Subgraph | `prompt_optimizer/` | 优化子图 |
| 循环（cycle） | `optimizer_graph.py` | 优化迭代 |
| Send API（扇出） | `optimizer_graph.py` | 并行评测候选 |
| interrupt / Command | `human_loop.py` | 人工评分 |
| stream / stream_mode="custom" | `api.py` / `server.py` / `ui/app.py` | 流式对话 |

---

## SDK 用法

### 1) Python 库

```python
from meta_agent import MetaAgent
from meta_agent.nodes.tools import DEFAULT_TOOLS

agent = MetaAgent()  # 或 MetaAgent(provider=..., sqlite_path="db.sqlite")
agent_with_tools = MetaAgent(tools=DEFAULT_TOOLS)  # 启用工具调用

# 会话（多轮，thread_id 隔离记忆）
agent.chat("你好，我叫小明")
agent.chat("我叫什么？", thread_id="t1")

# 工具调用（模型自主决定是否调用 calculator / get_current_time）
agent_with_tools.chat("帮我算 2 + 3 * 4")

# 流式
for token in agent.stream_chat("讲个笑话"):
    print(token, end="")

# 元代理：构建子 agent 并复用
agent.build_agent("做一个技术文档翻译 agent")
agent.invoke_agent("translator", "把「数据库索引」翻译成英文")
agent.list_agents()

# 提示词优化
result = agent.optimize_prompt(
    base_prompt="把中文翻译成英文",
    task="技术文档中译英",
    eval_set=[{"input": "数据库索引", "expected": "Database index"}],
    max_iter=3,
)
print(result["best_prompt"], result["best_score"])
```

### 2) HTTP 服务

```bash
curl -X POST http://localhost:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"你好","thread_id":"c1"}'          # SSE 流式

curl -X POST http://localhost:8000/agents/build \
  -H 'Content-Type: application/json' \
  -d '{"requirement":"做一个翻译 agent"}'

curl http://localhost:8000/agents                       # 列出已注册 agent

curl -X POST http://localhost:8000/optimize \
  -H 'Content-Type: application/json' \
  -d '{"base_prompt":"翻译","task":"中译英","eval_set":[{"input":"x","expected":"y"}]}'
```

---

## 第三方 provider 接入

实现 `BaseLLMProvider` 的 `generate` / `stream`，用 `@register_provider` 注册即可：

```python
from meta_agent.llm import BaseLLMProvider, register_provider

@register_provider("my_provider")
class MyProvider(BaseLLMProvider):
    def generate(self, messages, **kwargs) -> str:
        return "..."
    def stream(self, messages, **kwargs):
        yield "..."
```

然后 `META_AGENT_PROVIDER=my_provider` 即可使用。

---

## 项目结构

```
demo-test/
├── src/meta_agent/
│   ├── api.py                  # MetaAgent facade（SDK 入口）
│   ├── graph.py                # 主图装配
│   ├── state.py                # State 定义
│   ├── memory.py               # checkpointer 封装
│   ├── server.py               # FastAPI（REST + SSE）
│   ├── llm/                    # provider 抽象 + 内置实现
│   ├── nodes/                  # 路由 / 会话 / 元代理
│   ├── agents/                 # 规格 / 工厂 / 注册表
│   └── prompt_optimizer/       # 变异 / 评测 / Judge / 循环 / 人在环
├── ui/app.py                   # Streamlit 界面
├── examples/                   # 三个学习示例
└── tests/                      # pytest（mock provider，无需 key）
```

---

## 风险与缓解（设计要点）

- **LLM 输出不稳定** → 结构化输出带重试 + 降级兜底（`meta_builder.py`）
- **优化循环失控** → `max_iter` 硬上限 + 收敛阈值 + 候选/评测集规模可配置
- **评分不可靠** → 评测集 + LLM-as-Judge 组合加权，Judge 多次取均值
- **checkpointer 序列化崩溃** → State 只存可序列化数据，provider 通过 `build_graph` 注入
- **registry 生命周期/并发** → 磁盘持久化 + 线程锁
- **提示词注入** → 用户输入在进入生成 prompt 前做边界校验（可进一步加转义）

---

## 依赖

核心：`langgraph` `langchain-core` `pydantic` `python-dotenv`
对外：`fastapi` `uvicorn`；UI：`streamlit`
provider（可选）：`anthropic` `openai`；测试：`pytest` `httpx`
