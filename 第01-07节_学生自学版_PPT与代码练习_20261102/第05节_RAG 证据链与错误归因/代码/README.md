# Milvus合同入库与字段索引示例

教学目标：区分字段schema、向量/标量索引，以及查询过滤条件。
按Milvus 2.6.x服务端与PyMilvus 2.6.x接口编写；已核对官方API并做语法检查，当前环境未安装依赖，未连接真实Milvus执行端到端测试。

需要已有可连接的Milvus服务。此示例使用服务端，不使用Milvus Lite；代码不负责部署数据库。

在本目录执行：

```powershell
python -m pip install -r requirements.txt
$env:MILVUS_URI = 'http://localhost:19530'
# 如果服务开启认证，再设置：$env:MILVUS_TOKEN = '用户名:密码'
python milvus_contract_demo.py
```

默认读取附带的原创教学合同sample_contract.txt。换成自己的UTF-8 TXT：

```powershell
$env:CONTRACT_FILE = 'E:/documents/contract.txt'
$env:CONTRACT_COLLECTION = 'contract_chunks_demo_v2'
python milvus_contract_demo.py
```

首次加载BAAI/bge-small-zh-v1.5需要下载权重；也可事先按模型工具链配置缓存。模型用于演示，不代表合同检索任务的最优选型。向量维度从模型读取，问题与正文使用同一模型；问题按BGE说明添加检索指令。

脚本只创建新集合。集合名已存在会停止，不自动删除或覆盖。复用已有集合前应核对字段、维度、距离度量、模型身份和索引状态，不能只比对维度。

字段：

|字段|类型|本例索引与用途|
|---|---|---|
|id|INT64主键|自动生成每个文本块的标识|
|embedding|FLOAT_VECTOR|AUTOINDEX + COSINE，语义检索|
|contract_id|VARCHAR|INVERTED，限定合同|
|version|VARCHAR|INVERTED，限定明确版本|
|tenant_id|VARCHAR|INVERTED，配合服务端身份限定租户|
|status|VARCHAR|INVERTED，配合业务同步限定状态|
|chunk_no|INT64|保存段序号，本例不单独建索引|
|text|VARCHAR|保存正文供返回，本例未实现正文BM25|

`schema.add_field`定义字段；`indexes.add_index`准备索引配置；`client.create_index`真正提交建索引请求；`search(filter=...)`指定本次搜索范围。创建标量索引不会自动替查询加入过滤条件。

合同编号、版本、租户和状态由程序赋值。Milvus不会从合同文字自动判断这些业务属性；真实值通常来自合同管理系统或经核验的抽取结果。租户值必须来自可信身份，示例中的固定值只是演示，不能视为完整授权系统。active只是明确版本的筛选标签，不自动代表今天适用；按历史业务查询时需加入相应的有效期规则。

本例为直观演示，按空行分段，段号不等同于真实条款号。超过嵌入模型上限或VARCHAR字节长度会拒绝，避免悄悄截断。正式合同应按条款与层级解析，保留标题、表格、例外、原件ID及页码/段落位置。PDF、Word、扫描件须先解析，不能直接按TXT读取。

重复导入与版本迁移需要另行实现稳定主键、upsert/废止旧块和回归验证；脚本刻意不自动改动既有集合。

## 官方资料

- [创建Collection与schema](https://milvus.io/docs/v2.6.x/create-collection.md)
- [标量索引与create_index](https://milvus.io/docs/v2.6.x/index-scalar-fields.md)
- [带条件的向量检索](https://milvus.io/docs/v2.6.x/filtered-search.md)
- [BGE中文模型与查询指令](https://huggingface.co/BAAI/bge-small-zh-v1.5)
