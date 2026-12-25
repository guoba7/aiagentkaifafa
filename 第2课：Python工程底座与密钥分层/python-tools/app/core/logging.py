"""Structured JSON logging via loguru, with stdlib logging interception."""

import json
import logging
import os
import sys
from typing import Any

from loguru import logger

from app.core.config import Settings
from app.core.context import get_request_id


class InterceptHandler(logging.Handler):
    """Route stdlib logging records (uvicorn, libraries) into loguru."""

    def emit(self, record: logging.LogRecord) -> None:
        try:
            level = logger.level(record.levelname).name
        except ValueError:
            level = record.levelno

        frame, depth = logging.currentframe(), 2
        while frame and frame.f_code.co_filename == logging.__file__:
            frame = frame.f_back
            depth += 1

        logger.opt(depth=depth, exception=record.exc_info).log(level, record.getMessage())


def _json_formatter(record: dict[str, Any]) -> str:
    """Serialize a loguru record into a single-line JSON object."""
    payload: dict[str, Any] = {
        "time": record["time"].strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
        "level": record["level"].name,
        "message": record["message"],
        "logger": record["name"],
        "module": record["module"],
        "function": record["function"],
        "line": record["line"],
        "request_id": record["extra"].get("request_id") or get_request_id(),
    }

    if record["exception"]:
        payload["exception"] = record["exception"].value.__class__.__name__
        payload["traceback"] = record["exception"].traceback

    for key, value in record["extra"].items():
        if key != "request_id":
            payload[key] = value

    return json.dumps(payload, ensure_ascii=False, default=str)

def _json_authorService_formatter(record: dict[str, Any]) -> str:
    """Serialize a loguru record into a single-line JSON object."""
    payload: dict[str, Any] = {
        "time": record["time"].strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
        "level": record["level"].name,
        "message": record["message"],
        "logger": record["name"],
        "module": record["module"],
        "function": record["function"],
        "line": record["line"],
        "author_id": record["extra"].get("author_id") or get_request_id(),
        "request_id": record["extra"].get("request_id") or get_request_id(),
    }

    if record["exception"]:
        payload["exception"] = record["exception"].value.__class__.__name__
        payload["traceback"] = record["exception"].traceback

    for key, value in record["extra"].items():
        if key != "request_id":
            payload[key] = value

    return json.dumps(payload, ensure_ascii=False, default=str)


def setup_logging(settings: Settings) -> None:
    logger.remove()

    sink: Any = sys.stdout
    if settings.log_to_file:
        log_dir = os.path.dirname(settings.log_file) or "."
        os.makedirs(log_dir, exist_ok=True)
        sink = settings.log_file

    logger.add(
        sink,
        format=_json_formatter,
        level=settings.log_level,
        enqueue=False,
        backtrace=True,
        diagnose=settings.debug,
    )

    # Redirect stdlib logging into loguru.
    logging.basicConfig(handlers=[InterceptHandler()], level=0, force=True)
    for name in list(logging.root.manager.loggerDict):
        logging.getLogger(name).handlers = []
        logging.getLogger(name).propagate = True
