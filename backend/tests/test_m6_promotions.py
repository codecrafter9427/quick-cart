"""Campaign limits, category scope, and one referral per customer."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from threading import Thread

from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.models import Campaign, CampaignRedemption, Category, Inventory, Product, ReferralRedemption, Store


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _login(client: TestClient, email: str) -> str:
    res = client.post("/api/v1/auth/demo-login", json={"email": email, "password": "demo-password"})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def _cart(client: TestClient, token: str) -> tuple[str, str]:
    with SessionLocal() as db:
        kor = db.query(Store).filter(Store.code == "QC-KOR").one()
        row = (
            db.query(Product, Inventory)
            .join(Inventory, Inventory.product_id == Product.id)
            .filter(
                Product.is_active.is_(True),
                Product.price >= Decimal("99"),
                Inventory.store_id == kor.id,
                Inventory.quantity_on_hand >= 4,
            )
            .first()
        )
        assert row is not None
        product, _inv = row
        product_id = str(product.id)
        category_id = str(product.category_id)
    client.delete("/api/v1/cart", headers=_auth(token))
    added = client.put("/api/v1/cart/items", headers=_auth(token), json={"product_id": product_id, "quantity": 1})
    assert added.status_code == 200, added.text
    address_id = client.get("/api/v1/addresses", headers=_auth(token)).json()[0]["id"]
    return address_id, category_id


def _order(client: TestClient, token: str, address_id: str, **extra: str) -> object:
    return client.post(
        "/api/v1/orders",
        headers={**_auth(token), "Idempotency-Key": f"m6-{uuid.uuid4().hex}"},
        json={"address_id": address_id, "payment_method": "simulated_online", **extra},
    )


def test_per_customer_campaign_limit(client: TestClient, admin_token: str) -> None:
    token = _login(client, "customer2@demo.quickcart.local")
    address_id, _category = _cart(client, token)
    code = f"ONCE{uuid.uuid4().hex[:6]}".upper()
    now = datetime.now(timezone.utc)
    created = client.post(
        "/api/v1/admin/promotions/campaigns",
        headers=_auth(admin_token),
        json={
            "code": code,
            "name": "Once",
            "discount_type": "fixed",
            "discount_value": "10.00",
            "per_customer_limit": 1,
            "starts_at": (now - timedelta(days=1)).isoformat(),
            "ends_at": (now + timedelta(days=2)).isoformat(),
        },
    )
    assert created.status_code == 201, created.text
    first = _order(client, token, address_id, campaign_code=code)
    assert first.status_code == 201, first.text
    _cart(client, token)
    second = _order(client, token, address_id, campaign_code=code)
    assert second.status_code == 400
    assert second.json()["error"]["code"] == "campaign_customer_limit"


def test_expired_campaign_rejected(client: TestClient, admin_token: str, customer_token: str) -> None:
    address_id, _category = _cart(client, customer_token)
    code = f"OLD{uuid.uuid4().hex[:6]}".upper()
    now = datetime.now(timezone.utc)
    created = client.post(
        "/api/v1/admin/promotions/campaigns",
        headers=_auth(admin_token),
        json={
            "code": code,
            "name": "Expired",
            "discount_type": "fixed",
            "discount_value": "5.00",
            "starts_at": (now - timedelta(days=10)).isoformat(),
            "ends_at": (now - timedelta(days=1)).isoformat(),
        },
    )
    assert created.status_code == 201, created.text
    placed = _order(client, customer_token, address_id, campaign_code=code)
    assert placed.status_code == 400
    assert placed.json()["error"]["code"] == "campaign_expired"


def test_category_scope_rejects_other_products(client: TestClient, admin_token: str, customer_token: str) -> None:
    address_id, category_id = _cart(client, customer_token)
    with SessionLocal() as db:
        other = db.query(Category).filter(Category.id != uuid.UUID(category_id)).first()
        assert other is not None
        other_id = str(other.id)
    code = f"CAT{uuid.uuid4().hex[:6]}".upper()
    now = datetime.now(timezone.utc)
    created = client.post(
        "/api/v1/admin/promotions/campaigns",
        headers=_auth(admin_token),
        json={
            "code": code,
            "name": "Other category",
            "discount_type": "fixed",
            "discount_value": "5.00",
            "scope_type": "category",
            "scope_id": other_id,
            "starts_at": (now - timedelta(hours=1)).isoformat(),
            "ends_at": (now + timedelta(days=1)).isoformat(),
        },
    )
    assert created.status_code == 201, created.text
    placed = _order(client, customer_token, address_id, campaign_code=code)
    assert placed.status_code == 400
    assert placed.json()["error"]["code"] == "campaign_scope"


def test_referral_is_single_use_per_customer(client: TestClient, admin_token: str) -> None:
    owner = _login(client, "customer@demo.quickcart.local")
    buyer = _login(client, "customer2@demo.quickcart.local")
    owner_id = client.get("/api/v1/me", headers=_auth(owner)).json()["user_id"]
    buyer_id = client.get("/api/v1/me", headers=_auth(buyer)).json()["user_id"]
    with SessionLocal() as db:
        db.query(ReferralRedemption).filter(ReferralRedemption.new_user_id == uuid.UUID(buyer_id)).delete()
        db.commit()
    code = f"REF{uuid.uuid4().hex[:6]}".upper()
    created = client.post(
        "/api/v1/admin/promotions/referrals",
        headers=_auth(admin_token),
        json={"code": code, "owner_user_id": owner_id, "reward_amount": "15.00"},
    )
    assert created.status_code == 201, created.text
    address_id, _category = _cart(client, buyer)
    first = _order(client, buyer, address_id, referral_code=code)
    assert first.status_code == 201, first.text
    _cart(client, buyer)
    second = _order(client, buyer, address_id, referral_code=code)
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "referral_used"


def test_concurrent_campaign_usage_limit(client: TestClient, admin_token: str, customer_token: str) -> None:
    from app.services.promotions import campaign_discount

    code = f"CAP{uuid.uuid4().hex[:6]}".upper()
    now = datetime.now(timezone.utc)
    created = client.post(
        "/api/v1/admin/promotions/campaigns",
        headers=_auth(admin_token),
        json={
            "code": code,
            "name": "One total",
            "discount_type": "fixed",
            "discount_value": "5.00",
            "usage_limit": 1,
            "per_customer_limit": 5,
            "starts_at": (now - timedelta(hours=1)).isoformat(),
            "ends_at": (now + timedelta(days=1)).isoformat(),
        },
    )
    assert created.status_code == 201, created.text
    address_id, _category = _cart(client, customer_token)
    first = _order(client, customer_token, address_id)
    _cart(client, customer_token)
    second = _order(client, customer_token, address_id)
    assert first.status_code == 201 and second.status_code == 201
    order_ids = [uuid.UUID(first.json()["id"]), uuid.UUID(second.json()["id"])]
    user_id = uuid.UUID(client.get("/api/v1/me", headers=_auth(customer_token)).json()["user_id"])
    results: list[str] = []

    def attempt(order_id: uuid.UUID) -> None:
        with SessionLocal() as db:
            try:
                campaign, _amount = campaign_discount(
                    db, code=code, user_id=user_id, subtotal=Decimal("200"), product_ids=[]
                )
                db.add(CampaignRedemption(campaign_id=campaign.id, user_id=user_id, order_id=order_id))
                db.commit()
                results.append("ok")
            except Exception:
                db.rollback()
                results.append("no")

    threads = [Thread(target=attempt, args=(order_ids[0],)), Thread(target=attempt, args=(order_ids[1],))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert results.count("ok") == 1
    assert results.count("no") == 1
