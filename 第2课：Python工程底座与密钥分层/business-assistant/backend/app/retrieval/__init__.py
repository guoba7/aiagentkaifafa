"""检索服务层（RAG 的 R）：分块、向量化、pgvector 入库与相似度检索。

接口先行的核心：Embedder 是抽象协议，上层只依赖它；换供应商（哈希兜底 ↔ 语义向量）
无需改上层代码。chunker/embedder/vector_store 三者职责单一，组合成完整检索链路。
"""
