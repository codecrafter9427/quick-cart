"""Pytest fixtures for QuickCart M1 API tests."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.rate_limit import ai_rate_limiter, login_rate_limiter


@pytest.fixture(autouse=True)
def _reset_login_rate_limiter() -> None:
    login_rate_limiter.reset()
    login_rate_limiter.max_calls = 10
    ai_rate_limiter.reset()
    ai_rate_limiter.max_calls = 30
    yield
    login_rate_limiter.reset()
    login_rate_limiter.max_calls = 10
    ai_rate_limiter.reset()
    ai_rate_limiter.max_calls = 30


@pytest.fixture(scope="session", autouse=True)
def _ensure_platform() -> None:
    from app.db.session import SessionLocal
    from app.services.platform_seed import ensure_platform

    with SessionLocal() as db:
        ensure_platform(db)


@pytest.fixture(scope="session")
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def customer_token(client: TestClient) -> str:
    res = client.post(
        "/api/v1/auth/demo-login",
        json={"email": "customer@demo.quickcart.local", "password": "demo-password"},
    )
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


@pytest.fixture
def admin_token(client: TestClient) -> str:
    res = client.post(
        "/api/v1/auth/demo-login",
        json={"email": "admin@demo.quickcart.local", "password": "demo-password"},
    )
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


@pytest.fixture
def partner_token(client: TestClient) -> str:
    res = client.post(
        "/api/v1/auth/demo-login",
        json={"email": "rider@demo.quickcart.local", "password": "demo-password"},
    )
    assert res.status_code == 200, res.text
    return res.json()["access_token"]