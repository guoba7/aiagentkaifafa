"""Unified business error types, error codes and global exception handlers."""

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from loguru import logger
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.context import get_request_id


class ErrorCode:
    """Central registry of business error codes."""

    OK = 0
    VALIDATION_ERROR = 10001
    NOT_FOUND = 10002
    PERMISSION_DENIED = 10003
    RISK_BLOCKED = 10004
    LLM_ERROR = 20001
    INTERNAL_ERROR = 50000


class AppError(Exception):
    """Base class for all expected, business-level errors."""

    def __init__(
        self,
        code: int,
        message: str,
        http_status: int = 400,
        data: Any = None,
    ) -> None:
        self.code = code
        self.message = message
        self.http_status = http_status
        self.data = data
        super().__init__(message)


class NotFoundError(AppError):
    def __init__(self, message: str = "resource not found", data: Any = None) -> None:
        super().__init__(ErrorCode.NOT_FOUND, message, http_status=404, data=data)


class PermissionDeniedError(AppError):
    def __init__(self, message: str = "permission denied", data: Any = None) -> None:
        super().__init__(ErrorCode.PERMISSION_DENIED, message, http_status=403, data=data)


def _error_body(code: int, message: str, data: Any = None) -> dict[str, Any]:
    return {"code": code, "message": message, "data": data}


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
        logger.warning("business error", code=exc.code, path=request.url.path)
        return JSONResponse(
            status_code=exc.http_status,
            content=_error_body(exc.code, exc.message, exc.data),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content=_error_body(ErrorCode.VALIDATION_ERROR, "validation error", exc.errors()),
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        code = ErrorCode.INTERNAL_ERROR if exc.status_code >= 500 else exc.status_code
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_body(code, str(exc.detail)),
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception(
            "unhandled exception",
            path=request.url.path,
            request_id=get_request_id(),
        )
        return JSONResponse(
            status_code=500,
            content=_error_body(ErrorCode.INTERNAL_ERROR, "internal server error"),
        )
