"""M4 AI routes — recommendations, NL search, replenishment draft, no stock mutation."""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.models import Inventory, Product
from app.services.rate_limit import ai_rate_limiter


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _inventory_snapshot() -> dict[str, int]:
    with SessionLocal() as db:
        rows = db.query(Inventory).all()
        return {str(row.product_id): row.quantity_on_hand for row in rows}


def test_recommendations_returns_seed_products(client: TestClient, customer_token: str) -> None:
    res = client.post("/api/v1/ai/recommendations", headers=_auth(customer_token), json={})
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["requires_confirmation"] is False
    products = body["result"].get("products") or body["result"].get("recommendations") or []
    assert len(products) >= 1
    names = {p.get("name") for p in products}
    with SessionLocal() as db:
        trending = db.query(Product.name).filter(Product.is_trending.is_(True)).limit(1).scalar()
    assert trending in names or any(p.get("is_trending") for p in products)


def test_nl_search_returns_filters(client: TestClient, customer_token: str) -> None:
    res = client.post(
        "/api/v1/ai/nl-search",
        headers=_auth(customer_token),
        json={"query": "milk"},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    filters = body["result"].get("filters") or {}
    assert filters.get("q") == "milk" or "product_ids" in body["result"]
    product_ids = body["result"].get("product_ids") or []
    assert isinstance(product_ids, list)
    if product_ids:
        with SessionLocal() as db:
            product = db.query(Product).filter(Product.id == uuid.UUID(str(product_ids[0]))).one_or_none()
        assert product is not None
        assert "milk" in product.name.lower()


def test_replenishment_requires_confirmation(client: TestClient, admin_token: str) -> None:
    res = client.post("/api/v1/ai/replenishment-draft", headers=_auth(admin_token), json={})
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["requires_confirmation"] is True
    assert body["result"].get("stock_changed") is False
    lines = body["result"].get("lines") or body["result"].get("draft_lines") or []
    assert isinstance(lines, list)


def test_ai_does_not_mutate_inventory(client: TestClient, admin_token: str) -> None:
    before = _inventory_snapshot()
    client.post("/api/v1/ai/replenishment-draft", headers=_auth(admin_token), json={})
    client.post("/api/v1/ai/low-stock", headers=_auth(admin_token), json={})
    client.post("/api/v1/ai/demand-insights", headers=_auth(admin_token), json={})
    after = _inventory_snapshot()
    assert before == after


def test_ai_rate_limit_enforced(client: TestClient, customer_token: str, monkeypatch) -> None:
    from app.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "ai_rate_limit_per_minute", 2)
    ai_rate_limiter.reset()
    try:
        for i in range(2):
            res = client.post(
                "/api/v1/ai/shopping-assistant",
                headers=_auth(customer_token),
                json={"message": f"help {i}"},
            )
            assert res.status_code == 200, res.text
        res = client.post(
            "/api/v1/ai/shopping-assistant",
            headers=_auth(customer_token),
            json={"message": "one more"},
        )
        assert res.status_code == 429, res.text
        assert res.json()["error"]["code"] == "rate_limited"
    finally:
        ai_rate_limiter.reset()