"""追踪层：把每次运行的关键信息结构化落库，支撑「每节课有数字」。

tracer.py 提供 Tracer.finish() 在流式结束后落一条 runs 记录；api/runs.py 提供查询。
第 6 课在此之上做 trace 视图与聚合（平均 TTFB、命中率趋势等）。
"""
