"""v1 API router aggregation."""

from fastapi import APIRouter

from app.api.v1 import chat, health

router = APIRouter()
router.include_router(health.router, tags=["health"])
router.include_router(chat.router, tags=["chat"])
