"""权限 / 审计 / 多租户层（第 7 课，自研）。

为什么自研：可视化平台（Dify/Coze）导出物做不到细粒度 RBAC、配额与审计——
「要审计/配额/多租户就必须自研」。本包提供：
- rbac.py：角色（admin/operator/viewer）与权限判断。
- quota.py：每租户每日配额检查（超配拦截）。
- audit.py：审计日志落库。
- deps.py：FastAPI 依赖，从 X-API-Key 头解析租户/角色，供路由做鉴权。
"""
