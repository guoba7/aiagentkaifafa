"""鉴权依赖：从 X-API-Key 头解析租户身份，供路由做 RBAC/配额/审计。

设计原理：
- API key 是「服务端给租户签发的凭据」，前端请求时放在 X-API-Key 头（而非 URL 或 body，
  避免 key 进访问日志）。key 本身只存在服务端 tenants 表，前端只是携带。
- 用 FastAPI 依赖（Depends）注入：路由声明 current_tenant: Tenant = Depends(get_tenant)，
  FastAPI 在进路由前执行依赖，鉴权失败直接 401/403，业务代码无需重复判断。
- auth_enabled=false 时跳过鉴权（第 1~6 课无密钥跑通用），但仍返回一个默认身份，
  保证下游代码有 tenant 可用。
"""
from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException

from app.config import get_settings
from app.db import get_pool


@dataclass
class Tenant:
    """鉴权后的租户身份。id/name/role 供业务与审计使用。"""
    id: str
    name: str
    role: str


async def get_tenant(x_api_key: str | None = Header(default=None)) -> Tenant:
    """解析 X-API-Key → 查 tenants 表 → 返回租户身份；失败抛 401。

    无鉴权模式（auth_enabled=false）时返回默认租户，便于无密钥跑通。
    """
    settings = get_settings()
    if not settings.auth_enabled:
        return Tenant(id="default", name="default", role="admin")

    if not x_api_key:
        raise HTTPException(status_code=401, detail="缺少 X-API-Key 请求头")

    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT id, name, role FROM tenants WHERE api_key = $1", x_api_key
        )
    if row is None:
        raise HTTPException(status_code=401, detail="无效的 API key")
    return Tenant(id=row["id"], name=row["name"], role=row["role"])
