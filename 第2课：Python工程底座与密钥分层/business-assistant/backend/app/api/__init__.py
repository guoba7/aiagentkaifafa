"""API 路由层：HTTP 入口，职责仅限「参数校验 + 调用下层 + 组装响应」。

每个模块一个 router，在 main.py 统一 include。新增接口时遵循同构：
- 用 pydantic 模型声明请求体（自动校验）。
- 业务编排交给 core/，存储交给 db/tracing，本层不写业务逻辑。
- SSE 流式接口（chat/confirm）用 StreamingResponse + text/event-stream。
"""
