"""Consistent API error helpers: {error:{code,message,details}}."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = logging.getLogger("quickcart.errors")


def error_body(code: str, message: str, details: Any = None) -> dict[str, Any]:
    return {"error": {"code": code, "message": message, "details": details}}


def http_error(
    status_code: int,
    code: str,
    message: str,
    details: Any = None,
) -> HTTPException:
    return HTTPException(status_code=status_code, detail=error_body(code, message, details))


async def http_exception_handler(_request: Request, exc: HTTPException) -> JSONResponse:
    detail = exc.detail
    if isinstance(detail, dict) and "error" in detail:
        content = detail
    elif isinstance(detail, dict) and {"code", "message"} <= detail.keys():
        content = {"error": detail}
    else:
        content = error_body("http_error", str(detail))
    return JSONResponse(status_code=exc.status_code, content=content)


async def validation_exception_handler(
    _request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=error_body("validation_error", "Request validation failed", exc.errors()),
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    request_id = getattr(request.state, "request_id", None)
    logger.exception(
        "unhandled_error request_id=%s path=%s error_type=%s",
        request_id,
        request.url.path,
        type(exc).__name__,
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=error_body(
            "internal_error",
            "An unexpected error occurred",
            {"request_id": request_id} if request_id else None,
        ),
    )