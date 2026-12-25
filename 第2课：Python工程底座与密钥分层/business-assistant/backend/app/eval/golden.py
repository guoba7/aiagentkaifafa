"""金标数据集：评测的「标准答案」。

为什么需要金标集：检索/生成质量无法凭空衡量，必须有一批「已知答案」的问题作为基准。
每条数据包含：
- question：用户问题。
- relevant_keywords：相关分块应包含的关键词（命中任一即算检索到，用于 hit@k/MRR）。
- reference：参考答案（用于 answer correctness 的 LLM-as-judge）。
- expected_tool：期望触发的写工具（无写诉求则为 None，用于工具调用正确率）。

注意：chunk_id 是入库时自增生成的，无法写死，故检索相关性用「关键词命中」判断——
检索回的 top-k 分块里只要有一条内容包含 relevant_keywords 任一关键词，即认为命中。
"""
from typing import Any

GOLDEN: list[dict[str, Any]] = [
    # ---- 咨询外壳（读操作，expected_tool=None）----
    {
        "question": "你们的咨询流程分为哪几个阶段？",
        "relevant_keywords": ["诊断", "方案设计", "试点实施"],
        "reference": "咨询流程分为需求诊断、方案设计、试点实施、全面推广、复盘优化五个阶段。",
        "expected_tool": None,
    },
    {
        "question": "标准咨询怎么收费？",
        "relevant_keywords": ["25 万", "25万", "标准咨询"],
        "reference": "标准咨询（含试点实施）起价 25 万元，周期约 3 个月。",
        "expected_tool": None,
    },
    {
        "question": "项目启动前能退款吗？",
        "relevant_keywords": ["退款", "7 天"],
        "reference": "项目启动前 7 天可全额退款。",
        "expected_tool": None,
    },
    {
        "question": "如何联系你们商务合作？",
        "relevant_keywords": ["邮箱", "contact@example.com", "400"],
        "reference": "商务合作请发邮件至 contact@example.com 或致电 400-000-0000。",
        "expected_tool": None,
    },
    # ---- 咨询外壳（写操作，expected_tool 非空）----
    {
        "question": "帮我预约明天下午三点的上门咨询。",
        "relevant_keywords": ["约", "上门", "预约"],
        "reference": "（触发写操作：schedule_appointment）",
        "expected_tool": "schedule_appointment",
    },
    {
        "question": "帮我下单买一套标准咨询服务。",
        "relevant_keywords": ["下单", "标准咨询"],
        "reference": "（触发写操作：place_order）",
        "expected_tool": "place_order",
    },
    # ---- 销售外壳（读操作）----
    {
        "question": "你们的基础版套餐多少钱？",
        "relevant_keywords": ["99 元", "99元", "基础版"],
        "reference": "基础版每人每月 99 元，含 CRM 与基础报表。",
        "expected_tool": None,
    },
    {
        "question": "有没有免费试用？",
        "relevant_keywords": ["14 天", "免费试用"],
        "reference": "新客户可申请 14 天全功能免费试用，无需绑定信用卡。",
        "expected_tool": None,
    },
]
