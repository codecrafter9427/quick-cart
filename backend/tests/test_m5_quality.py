"""M5 quality smoke: health, OpenAPI surface, errors, catalog latency."""

from __future__ import annotations

import time

from fastapi.testclient import TestClient

from app import __version__


def test_health_and_meta(client: TestClient) -> None:
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["service"] == "quickcart"
    assert health.json()["version"] == __version__

    ready = client.get("/ready")
    assert ready.status_code == 200
    assert ready.json()["database"] == "ok"

    meta = client.get("/api/v1/meta")
    assert meta.status_code == 200
    body = meta.json()
    assert body["version"] == __version__
    assert body["milestone"] in __version__
    assert body["api_prefix"] == "/api/v1"


def test_unauthorized_error_shape(client: TestClient) -> None:
    res = client.get("/api/v1/me")
    assert res.status_code == 401
    err = res.json()["error"]
    assert "code" in err and "message" in err


def test_openapi_includes_ai_and_delivery(client: TestClient) -> None:
    res = client.get("/openapi.json")
    assert res.status_code == 200
    paths = res.json()["paths"]
    assert any("/ai/" in p for p in paths)
    assert any(p.startswith("/api/v1/delivery") for p in paths)
    assert "/api/v1/meta" in paths


def test_catalog_list_responds_quickly(client: TestClient, customer_token: str) -> None:
    started = time.perf_counter()
    res = client.get(
        "/api/v1/products",
        headers={"Authorization": f"Bearer {customer_token}"},
        params={"page_size": 20},
    )
    elapsed = time.perf_counter() - started
    assert res.status_code == 200, res.text
    assert "items" in res.json()
    assert elapsed < 2.0, f"catalog too slow: {elapsed:.2f}s"
