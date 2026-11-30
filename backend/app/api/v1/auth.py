"""Demo login, registration, and simulated OTP auth."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.config import Settings
from app.db.session import get_db
from app.dependencies import get_current_settings
from app.errors import http_error
from app.models import CustomerProfile, User
from app.models.enums import UserRole
from app.schemas.auth import (
    OtpRequestBody,
    OtpRequestResponse,
    OtpVerifyBody,
    OtpVerifyResponse,
    RegisterRequest,
    RegisterResponse,
)
from app.schemas.common import DemoLoginRequest, DemoLoginResponse
from app.security import create_access_token, hash_password, verify_password
from app.services.rate_limit import login_rate_limiter

router = APIRouter(prefix="/auth", tags=["auth"])


def _apply_login_rate_limit(request: Request, email: str, settings: Settings) -> None:
    client_host = request.client.host if request.client else "unknown"
    rate_key = f"{client_host}:{email}"
    login_rate_limiter.max_calls = max(1, settings.login_rate_limit_per_minute)
    if not login_rate_limiter.allow(rate_key):
        raise http_error(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "rate_limited",
            "Too many login attempts. Try again shortly.",
            {"retry_after_seconds": 60},
        )


@router.post("/demo-login", response_model=DemoLoginResponse)
async def demo_login(
    body: DemoLoginRequest,
    request: Request,
    settings: Settings = Depends(get_current_settings),
    db: Session = Depends(get_db),
) -> DemoLoginResponse:
    if not settings.demo_mode:
        raise http_error(
            status.HTTP_501_NOT_IMPLEMENTED,
            "auth_not_implemented",
            "Non-demo auth is not available yet",
        )

    email = body.email.strip().lower()
    _apply_login_rate_limit(request, email, settings)

    user = db.query(User).filter(User.email == email, User.is_active.is_(True)).one_or_none()
    if user is None or not verify_password(body.password, user.password_hash):
        raise http_error(
            status.HTTP_401_UNAUTHORIZED,
            "invalid_credentials",
            "Invalid email or password",
        )

    token = create_access_token(
        user_id=user.id,
        role=user.role,
        email=user.email,
        settings=settings,
    )
    return DemoLoginResponse(
        access_token=token,
        user_id=user.id,
        role=user.role,
        display_name=user.display_name,
        email=user.email,
        expires_in_hours=settings.jwt_access_token_hours,
        message=(
            "Demo login — local JWT; not production auth. "
            f"Token TTL ~{settings.jwt_access_token_hours}h."
        ),
    )


@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
async def register(
    body: RegisterRequest,
    settings: Settings = Depends(get_current_settings),
    db: Session = Depends(get_db),
) -> RegisterResponse:
    if not settings.demo_mode:
        raise http_error(
            status.HTTP_501_NOT_IMPLEMENTED,
            "auth_not_implemented",
            "Registration is demo-only in M1",
        )

    email = body.email.strip().lower()
    existing = db.query(User).filter(User.email == email).one_or_none()
    if existing is not None:
        raise http_error(
            status.HTTP_409_CONFLICT,
            "email_exists",
            "An account with this email already exists",
        )

    phone = body.phone.strip() if body.phone else None
    user = User(
        email=email,
        password_hash=hash_password(body.password),
        display_name=body.display_name.strip(),
        phone=phone,
        role=UserRole.CUSTOMER.value,
        is_active=True,
    )
    db.add(user)
    db.flush()
    db.add(CustomerProfile(user_id=user.id, preferred_language="en"))
    db.commit()
    db.refresh(user)

    token = create_access_token(
        user_id=user.id,
        role=user.role,
        email=user.email,
        settings=settings,
    )
    return RegisterResponse(
        access_token=token,
        user_id=str(user.id),
        email=user.email,
        display_name=user.display_name,
    )


@router.post("/otp/request", response_model=OtpRequestResponse)
async def otp_request(
    body: OtpRequestBody,
    settings: Settings = Depends(get_current_settings),
) -> OtpRequestResponse:
    if not settings.demo_mode:
        raise http_error(
            status.HTTP_501_NOT_IMPLEMENTED,
            "auth_not_implemented",
            "OTP is simulated in demo mode only",
        )
    return OtpRequestResponse(
        message="OTP sent (simulated). Use the demo code in verify.",
        demo_otp=settings.demo_otp_code if settings.demo_mode else None,
    )


@router.post("/otp/verify", response_model=OtpVerifyResponse)
async def otp_verify(
    body: OtpVerifyBody,
    settings: Settings = Depends(get_current_settings),
    db: Session = Depends(get_db),
) -> OtpVerifyResponse:
    if not settings.demo_mode:
        raise http_error(
            status.HTTP_501_NOT_IMPLEMENTED,
            "auth_not_implemented",
            "OTP is simulated in demo mode only",
        )
    if body.otp.strip() != settings.demo_otp_code:
        raise http_error(status.HTTP_401_UNAUTHORIZED, "invalid_otp", "Invalid OTP")

    phone = body.phone.strip()
    user = db.query(User).filter(User.phone == phone, User.is_active.is_(True)).one_or_none()
    if user is None:
        raise http_error(status.HTTP_401_UNAUTHORIZED, "user_not_found", "No user for this phone")

    token = create_access_token(
        user_id=user.id,
        role=user.role,
        email=user.email,
        settings=settings,
    )
    return OtpVerifyResponse(
        access_token=token,
        user_id=str(user.id),
        role=user.role,
        email=user.email,
    )