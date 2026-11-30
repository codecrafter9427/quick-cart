"""M6 pilot guards — JWT secret refusal outside demo mode."""

from __future__ import annotations

import pytest

from app.config import Settings
from app.startup_checks import InsecureSettingsError, validate_settings_for_runtime


def _settings(**overrides: object) -> Settings:
    base = dict(
        database_url="postgresql+psycopg://quickcart:quickcart@localhost:5438/quickcart",
        jwt_secret="change-me-demo-secret",
        demo_mode=True,
    )
    base.update(overrides)
    return Settings(**base)


def test_demo_mode_allows_placeholder_secret() -> None:
    validate_settings_for_runtime(_settings(demo_mode=True, jwt_secret="change-me-demo-secret"))


def test_pilot_mode_rejects_placeholder_secret() -> None:
    with pytest.raises(InsecureSettingsError):
        validate_settings_for_runtime(_settings(demo_mode=False, jwt_secret="change-me-demo-secret"))


def test_pilot_mode_rejects_short_secret() -> None:
    with pytest.raises(InsecureSettingsError):
        validate_settings_for_runtime(_settings(demo_mode=False, jwt_secret="short-but-not-placeholder"))


def test_pilot_mode_accepts_long_secret() -> None:
    validate_settings_for_runtime(
        _settings(demo_mode=False, jwt_secret="pilot-secret-at-least-thirty-two-characters")
    )
