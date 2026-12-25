"""管理接口：审计日志与租户查询（第 7 课）。

为什么需要独立的管理面：审计与租户信息是敏感数据，只有 admin 角色能看；
operator/viewer 访问会被 403 拦截，体现 RBAC 的「越权拦截」。
"""
from fastapi import APIRouter, Depends, HTTPException

from app.auth.deps import Tenant, get_tenant
from app.auth.rbac import can_admin
from app.db import get_pool

router = APIRouter()


@router.get("/admin/audit")
async def list_audit(limit: int = 50, tenant: Tenant = Depends(get_tenant)):
    """返回最近的审计日志（仅 admin）。"""
    if not can_admin(tenant.role):
        raise HTTPException(status_code=403, detail="仅 admin 可查看审计日志")
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT tenant_id, action, detail, created_at FROM audit_logs ORDER BY id DESC LIMIT $1",
            limit,
        )
    return [
        {
            "tenant_id": r["tenant_id"],
            "action": r["action"],
            "detail": r["detail"],
            "created_at": r["created_at"].isoformat(),
        }
        for r in rows
    ]


@router.get("/admin/tenants")
async def list_tenants(tenant: Tenant = Depends(get_tenant)):
    """返回租户清单及其配额（仅 admin）。"""
    if not can_admin(tenant.role):
        raise HTTPException(status_code=403, detail="仅 admin 可查看租户")
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT id, name, role, quota FROM tenants ORDER BY id")
    return [dict(r) for r in rows]
