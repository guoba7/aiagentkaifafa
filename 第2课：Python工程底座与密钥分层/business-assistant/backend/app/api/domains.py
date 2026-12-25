"""领域（外壳）查询：返回可用外壳列表，供前端渲染切换下拉（第 8 课）。

外壳可切换的对外入口：前端拿到 [{name, title}] 渲染选择器，切换后 POST /chat 带
domain 参数，后端按领域加载不同提示词/知识库/工具，引擎零改动。
"""
from fastapi import APIRouter

from app.core.domains import list_domains

router = APIRouter()


@router.get("/domains")
async def domains():
    """返回可用领域清单（name + 展示标题）。"""
    return list_domains()
