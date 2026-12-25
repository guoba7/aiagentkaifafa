"""Milvus 2.6.x + PyMilvus 2.6.x: contract schema, indexes, insert, search.

Run against a running Milvus server. This script creates a new demo collection;
it never drops or overwrites an existing collection. See README.md.
"""
import os
import re
from pathlib import Path

from pymilvus import DataType, MilvusClient
from sentence_transformers import SentenceTransformer

COLLECTION = os.getenv('CONTRACT_COLLECTION', 'contract_chunks_demo_v1')
CONTRACT_ID = 'HT-001'
VERSION = 'v1'
TENANT_ID = 'company_A'  # Demo only; service obtains real scope from trusted identity.
MODEL = 'BAAI/bge-small-zh-v1.5'


def main():
    client = MilvusClient(
        uri=os.getenv('MILVUS_URI', 'http://localhost:19530'),
        token=os.getenv('MILVUS_TOKEN', ''),
    )
    try:
        if client.has_collection(collection_name=COLLECTION):
            raise RuntimeError(
                f'集合 {COLLECTION} 已存在。请用 CONTRACT_COLLECTION 指定新演示集合；'
                '复用已有集合前应核对schema、索引和嵌入模型。本示例不自动删除数据。'
            )

        filename = Path(os.getenv('CONTRACT_FILE', str(Path(__file__).with_name('sample_contract.txt'))))
        # Teaching splitter: one blank-line-separated paragraph per chunk.
        # Real parsing must retain clause headings, exceptions and table relations.
        raw = filename.read_text(encoding='utf-8-sig')
        chunks = [p.strip() for p in re.split(r'\n\s*\n', raw) if p.strip()]
        if not chunks:
            raise ValueError('合同文本为空。')

        encoder = SentenceTransformer(MODEL)  # First use downloads model weights.
        dim = encoder.get_sentence_embedding_dimension()
        for i, text in enumerate(chunks, 1):
            tokens = encoder.tokenizer(text, truncation=False)['input_ids']
            if len(tokens) > encoder.max_seq_length or len(text.encode('utf-8')) > 8192:
                raise ValueError(f'第{i}段过长，请按条款进一步拆分并保留条件，避免嵌入截断。')
        vectors = encoder.encode(chunks, normalize_embeddings=True).tolist()

        # 1. Schema: decide what every searchable chunk stores.
        schema = client.create_schema(auto_id=True, enable_dynamic_field=False)
        schema.add_field(field_name='id', datatype=DataType.INT64, is_primary=True)
        for name, size in [('contract_id', 64), ('version', 32),
                           ('tenant_id', 64), ('status', 16), ('text', 8192)]:
            schema.add_field(field_name=name, datatype=DataType.VARCHAR, max_length=size)
        schema.add_field(field_name='chunk_no', datatype=DataType.INT64)
        schema.add_field(field_name='embedding', datatype=DataType.FLOAT_VECTOR, dim=dim)
        client.create_collection(collection_name=COLLECTION, schema=schema)

        # 2. Index definitions. add_index only prepares configuration;
        # create_index sends the actual build request to Milvus.
        indexes = client.prepare_index_params()
        indexes.add_index(field_name='embedding', index_name='idx_embedding',
                          index_type='AUTOINDEX', metric_type='COSINE')
        for field in ['contract_id', 'version', 'tenant_id', 'status']:
            indexes.add_index(field_name=field, index_name=f'idx_{field}',
                              index_type='INVERTED')
        client.create_index(collection_name=COLLECTION, index_params=indexes)
        client.load_collection(collection_name=COLLECTION)

        # 3. Metadata is supplied by this program, not inferred by Milvus.
        rows = [dict(contract_id=CONTRACT_ID, version=VERSION, tenant_id=TENANT_ID,
                     status='active', chunk_no=i, text=text, embedding=vector)
                for i, (text, vector) in enumerate(zip(chunks, vectors), 1)]
        for start in range(0, len(rows), 64):
            client.insert(collection_name=COLLECTION, data=rows[start:start+64])

        # 4. Document and question vectors use the same model.
        # BGE's query instruction is applied to questions, not document passages.
        question = '付款期限是多少天？'
        query = encoder.encode(
            ['为这个句子生成表示以用于检索相关文章：' + question],
            normalize_embeddings=True,
        ).tolist()
        # Fixed demo values. Real services construct the scope from authorization
        # and the selected contract/version, rather than accepting arbitrary scope.
        scope = ('tenant_id == "company_A" and contract_id == "HT-001" '
                 'and version == "v1" and status == "active"')
        results = client.search(
            collection_name=COLLECTION, data=query, anns_field='embedding',
            filter=scope, limit=min(3, len(chunks)),
            search_params={'metric_type': 'COSINE', 'params': {}},
            output_fields=['contract_id', 'version', 'chunk_no', 'text'],
            consistency_level='Strong',  # Demo must see the just-inserted chunks.
        )
        print('已创建索引：', client.list_indexes(collection_name=COLLECTION))
        for hit in results[0]:
            print('相似度：', hit['distance'], '证据：', hit['entity'])
    finally:
        client.close()


if __name__ == '__main__':
    main()
