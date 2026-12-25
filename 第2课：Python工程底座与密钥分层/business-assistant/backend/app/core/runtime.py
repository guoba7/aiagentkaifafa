"""运行时共享单例：图 / checkpointer / 向量库 / 追踪器进程内只建一次。

为什么需要这个模块（而非在 api/chat.py、api/confirm.py 各自 build）：
LangGraph 的 interrupt 依赖 checkpointer 持久化状态——/chat 里 interrupt 暂停后，
/confirm 要用 Command(resume=...) 恢复，前提是两者拿到的是**同一个 checkpointer 实例**
（按 thread_id 寻址）。若两个端点各自 build_graph()，就各有一份 InMemorySaver，
/confirm 在自己的空 checkpointer 里找不到 /chat 存的状态，自然报「没有待确认的操作」。

故把图与 checkpointer 提升为进程级单例，多个路由共享，保证 interrupt/resume 状态一致。
"""
from app.core.graph import build_graph
from app.retrieval.embedder import get_embedder
from app.retrieval.vector_store import VectorStore
from app.tracing.tracer import Tracer

# 模块级单例：首次 import 时构造，进程内复用。
vector_store = VectorStore(get_embedder())
graph, checkpointer = build_graph(vector_store)
tracer = Tracer()
