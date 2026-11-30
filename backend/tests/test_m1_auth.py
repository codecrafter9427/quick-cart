"""M1 auth and health smoke tests (require migrate + seed)."""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient


def test_health_200(client: TestClient) -> None:
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["service"] == "quickcart"


def test_demo_login_admin_success(client: TestClient) -> None:
    res = client.post(
        "/api/v1/auth/demo-login",
        json={"email": "admin@demo.quickcart.local", "password": "demo-password"},
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["role"] == "admin"
    assert data["access_token"]
    assert data["email"] == "admin@demo.quickcart.local"


def test_demo_login_bad_password_401(client: TestClient) -> None:
    res = client.post(
        "/api/v1/auth/demo-login",
        json={"email": "admin@demo.quickcart.local", "password": "wrong-password"},
    )
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "invalid_credentials"


def test_me_with_token(client: TestClient, admin_token: str) -> None:
    res = client.get("/api/v1/me", headers={"Authorization": f"Bearer {admin_token}"})
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["role"] == "admin"
    assert data["email"] == "admin@demo.quickcart.local"


def test_register_creates_customer(client: TestClient) -> None:
    email = f"pytest-{uuid.uuid4().hex[:8]}@example.com"
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "demo-password",
            "display_name": "Pytest Customer",
            "phone": "+919999000111",
        },
    )
    assert res.status_code == 201, res.text
    data = res.json()
    assert data["role"] == "customer"
    assert data["email"] == email