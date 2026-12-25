"""评测层（第 5 课）：检索 / 生成 / 工具调用三件套闭环。

用数据回答「助手答得对不对、检索准不准、工具调用对不对」，而不是靠聊天截图。
- golden.py：金标数据集（问题 + 相关分块 + 参考答案 + 期望工具）。
- retrieval.py：hit@k / MRR 检索命中率。
- judge.py：LLM-as-judge 打 faithfulness（忠于上下文）与 answer correctness。
- tools_eval.py：工具调用正确率。
- run.py：一键跑完三件套，输出数字。
"""
