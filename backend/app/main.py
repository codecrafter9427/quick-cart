"""QuickCart FastAPI application entrypoint."""

from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import __version__
from app.api.v1.router import api_router
from app.config import get_settings
from app.db.session import SessionLocal
from app.errors import (
    http_exception_handler,
    unhandled_exception_handler,
    validation_exception_handler,
)
from app.middleware import RequestContextMiddleware
from app.schemas.common import HealthResponse, MetaResponse, ReadyResponse
from app.startup_checks import validate_settings_for_runtime

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)

settings = get_settings()
validate_settings_for_runtime(settings)

app = FastAPI(
    title="QuickCart",
    description=(
        "Quick-commerce portfolio MVP — Milestone 6: pilot ops docs "
        "(deploy, backup, data handling). Not a production GA claim."
    ),
    version=__version__,
)

origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins or ["http://localhost:3006"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(RequestContextMiddleware)

app.add_exception_handler(StarletteHTTPException, http_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)

app.include_router(api_router, prefix="/api/v1")


@app.get("/health", response_model=HealthResponse, tags=["health"])
async def health() -> HealthResponse:
    return HealthResponse(status="ok", service="quickcart", version=__version__)


@app.get("/api/v1/meta", response_model=MetaResponse, tags=["health"])
async def meta() -> MetaResponse:
    return MetaResponse(
        version=__version__,
        milestone="m6",
        demo_mode=settings.demo_mode,
        ai_provider=settings.ai_provider,
    )


@app.get("/ready", response_model=ReadyResponse, tags=["health"])
async def ready() -> ReadyResponse:
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
        return ReadyResponse(status="ready", service="quickcart", version=__version__, database="ok")
    except Exception:
        from fastapi import status as http_status

        from app.errors import http_error

        raise http_error(
            http_status.HTTP_503_SERVICE_UNAVAILABLE,
            "not_ready",
            "Database is unavailable",
            {"database": "error"},
        ) from None