"""Health check and an example endpoint demonstrating unified errors."""

from fastapi import APIRouter

from app.core.exceptions import NotFoundError
from app.core.response import ok
from app.schemas import User

router = APIRouter()


@router.get("/health")
def health():
    return ok({"status": "ok"})


@router.get("/users/{user_id}")
def get_user(user_id: int):
    if user_id <= 0:
        raise NotFoundError(f"user {user_id} not found")
    return ok(User(id=user_id, name=f"user-{user_id}"))
