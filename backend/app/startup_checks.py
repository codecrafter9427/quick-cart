"""Startup / configuration guards (portfolio pilot — not a security certification)."""

from __future__ import annotations

from app.config import Settings

_WEAK_JWT_SECRETS = frozenset(
    {
        "",
        "change-me-demo-secret",
        "ci-demo-secret",
        "secret",
        "jwt-secret",
        "changeme",
    }
)


class InsecureSettingsError(RuntimeError):
    """Raised when non-demo settings use weak or default secrets."""


def validate_settings_for_runtime(settings: Settings) -> None:
    if settings.demo_mode:
        return
    secret = (settings.jwt_secret or "").strip()
    if secret.lower() in {s.lower() for s in _WEAK_JWT_SECRETS} or len(secret) < 32:
        raise InsecureSettingsError(
            "DEMO_MODE=false requires a strong JWT_SECRET "
            "(at least 32 characters, not a documented placeholder). "
            "See .env.example prod-like section."
        )