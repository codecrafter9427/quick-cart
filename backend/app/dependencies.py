"""FastAPI dependencies — demo JWT auth."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, status
from sqlalchemy.orm import Session

from app.ai import get_ai_provider
from app.ai.provider import AIProvider
from app.config import Settings, get_settings
from app.db.session import get_db
from app.errors import http_error
from app.models import User
from app.security import decode_access_token


@dataclass(frozen=True)
class AuthContext:
    user_id: uuid.UUID
    role: str
    email: str
    display_name: str


def get_current_settings() -> Settings:
    return get_settings()


def get_provider() -> AIProvider:
    return get_ai_provider()


async def get_auth_context(
    authorization: Annotated[str | None, Header()] = None,
    settings: Settings = Depends(get_current_settings),
    db: Session = Depends(get_db),
) -> AuthContext:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise http_error(status.HTTP_401_UNAUTHORIZED, "unauthorized", "Missing Bearer token")
    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise http_error(status.HTTP_401_UNAUTHORIZED, "unauthorized", "Missing Bearer token")

    try:
        payload = decode_access_token(token, settings)
        user_id = uuid.UUID(str(payload["sub"]))
        role = str(payload["role"])
        email = str(payload["email"])
    except (ValueError, KeyError, TypeError):
        raise http_error(
            status.HTTP_401_UNAUTHORIZED,
            "invalid_token",
            "Invalid or expired access token",
        ) from None

    user = db.query(User).filter(User.id == user_id, User.is_active.is_(True)).one_or_none()
    if user is None:
        raise http_error(status.HTTP_401_UNAUTHORIZED, "unauthorized", "User not found or inactive")
    if user.role != role or user.email != email:
        raise http_error(
            status.HTTP_401_UNAUTHORIZED,
            "invalid_token",
            "Token claims do not match user",
        )

    return AuthContext(
        user_id=user.id,
        role=user.role,
        email=user.email,
        display_name=user.display_name,
    )


def require_role(*allowed_roles: str):
    """Dependency factory — requires authenticated user with one of the given roles."""

    allowed = frozenset(allowed_roles)

    async def _dep(auth: AuthContext = Depends(get_auth_context)) -> AuthContext:
        if auth.role not in allowed:
            raise http_error(
                status.HTTP_403_FORBIDDEN,
                "forbidden",
                "Insufficient permissions for this action",
                {"required_roles": list(allowed)},
            )
        return auth

    return _dep


def require_permission(permission: str):
    """Dependency factory. The permission must exist on the caller's role."""

    async def _dep(
        auth: AuthContext = Depends(get_auth_context),
        db: Session = Depends(get_db),
    ) -> AuthContext:
        from app.services.access import role_has_permission

        if not role_has_permission(db, auth.role, permission):
            raise http_error(
                status.HTTP_403_FORBIDDEN,
                "forbidden",
                "Insufficient permissions for this action",
                {"required_permission": permission},
            )
        return auth

    return _dep


async def enforce_ai_rate_limit(
    auth: AuthContext = Depends(get_auth_context),
    settings: Settings = Depends(get_current_settings),
) -> AuthContext:
    """In-memory AI rate limit per user (single-process)."""
    from app.services.rate_limit import ai_rate_limiter

    ai_rate_limiter.max_calls = max(1, settings.ai_rate_limit_per_minute)
    rate_key = f"{auth.user_id}"
    if not ai_rate_limiter.allow(rate_key):
        raise http_error(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "rate_limited",
            "Too many AI requests. Try again shortly.",
            {"retry_after_seconds": 60},
        )
    return auth


def require_role_with_ai_rate(*allowed_roles: str):
    """Role gate after AI rate limit (for /ai routes)."""

    allowed = frozenset(allowed_roles)

    async def _dep(auth: AuthContext = Depends(enforce_ai_rate_limit)) -> AuthContext:
        if auth.role not in allowed:
            raise http_error(
                status.HTTP_403_FORBIDDEN,
                "forbidden",
                "Insufficient permissions for this action",
                {"required_roles": list(allowed)},
            )
        return auth

    return _dep