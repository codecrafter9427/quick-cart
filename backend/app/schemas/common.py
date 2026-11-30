"""Shared API response shapes."""

from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app import __version__


class ErrorBody(BaseModel):
    code: str
    message: str
    details: Any | None = None


class ErrorResponse(BaseModel):
    error: ErrorBody


class HealthResponse(BaseModel):
    status: str = "ok"
    service: str = "quickcart"
    version: str = __version__


class ReadyResponse(BaseModel):
    status: str = "ready"
    service: str = "quickcart"
    version: str = __version__
    database: str = "ok"


class MetaResponse(BaseModel):
    service: str = "quickcart"
    version: str = __version__
    milestone: str = "m6"
    demo_mode: bool = True
    ai_provider: str = "demo"
    api_prefix: str = "/api/v1"


class DemoLoginRequest(BaseModel):
    email: str = Field(..., examples=["admin@demo.quickcart.local"])
    password: str = Field(..., examples=["demo-password"])


class DemoLoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: UUID
    role: str
    display_name: str
    email: str
    demo: bool = True
    expires_in_hours: int | None = None
    message: str = "Demo login — local JWT; not production auth."


class MeResponse(BaseModel):
    user_id: UUID
    email: str
    display_name: str
    role: str
    phone: str | None = None
    is_active: bool = True