"""Wallet, slots, reviews, and one-time loyalty earn."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from threading import Thread

from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.models import Inventory, Order, OrderItem, Product, SlotTemplate, Store, User
from app.services.experience import debit_wallet, earn_loyalty, loyalty_points


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _login(client: TestClient, email: str) -> str:
    res = client.post("/api/v1/auth/demo-login", json={"email": email, "password": "demo-password"})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def test_wallet_cannot_go_negative(client: TestClient, admin_token: str, customer_token: str) -> None:
    me = client.get("/api/v1/me", headers=_auth(customer_token)).json()
    credited = client.post(
        "/api/v1/admin/wallets/credit",
        headers=_auth(admin_token),
        json={"user_id": me["user_id"], "amount": "40.00"},
    )
    assert credited.status_code == 200, credited.text
    balance = Decimal(credited.json()["balance"])
    with SessionLocal() as db:
        user_id = uuid.UUID(me["user_id"])
        try:
            debit_wallet(db, user_id=user_id, amount=balance + Decimal("1.00"), entry_type="debit")
            db.commit()
            raised = False
        except Exception as exc:
            raised = True
            assert getattr(exc, "status_code", None) == 400 or "wallet_insufficient" in str(exc)
    assert raised


def test_concurrent_debits_cannot_overspend(client: TestClient, admin_token: str) -> None:
    other = _login(client, "customer2@demo.quickcart.local")
    me = client.get("/api/v1/me", headers=_auth(other)).json()
    credited = client.post(
        "/api/v1/admin/wallets/credit",
        headers=_auth(admin_token),
        json={"user_id": me["user_id"], "amount": "100.00"},
    )
    assert credited.status_code == 200, credited.text
    balance = Decimal(credited.json()["balance"])
    results: list[str] = []

    def attempt() -> None:
        with SessionLocal() as db:
            try:
                debit_wallet(db, user_id=uuid.UUID(me["user_id"]), amount=balance, entry_type="debit")
                db.commit()
                results.append("ok")
            except Exception:
                db.rollback()
                results.append("no")

    threads = [Thread(target=attempt), Thread(target=attempt)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert results.count("ok") == 1
    assert results.count("no") == 1


def test_review_rejected_before_delivery(client: TestClient, customer_token: str) -> None:
    me = client.get("/api/v1/me", headers=_auth(customer_token)).json()
    with SessionLocal() as db:
        delivered_products = {
            row[0]
            for row in db.query(OrderItem.product_id)
            .join(Order, Order.id == OrderItem.order_id)
            .filter(Order.user_id == uuid.UUID(me["user_id"]), Order.status == "delivered")
            .all()
        }
        product = (
            db.query(Product)
            .filter(Product.is_active.is_(True), Product.id.notin_(delivered_products or [uuid.uuid4()]))
            .first()
        )
        assert product is not None
        product_id = str(product.id)
    res = client.post(
        f"/api/v1/products/{product_id}/reviews",
        headers=_auth(customer_token),
        json={"rating": 5, "body": "Too soon"},
    )
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "review_not_allowed"


def test_slot_over_capacity_is_rejected(client: TestClient, customer_token: str) -> None:
    start = datetime.now(timezone.utc).replace(microsecond=0) + timedelta(days=2)
    end = start + timedelta(hours=1)
    with SessionLocal() as db:
        store = db.query(Store).filter(Store.code == "QC-KOR").one()
        db.add(SlotTemplate(store_id=store.id, label="test-slot", slot_start=start, slot_end=end, capacity=1))
        product = (
            db.query(Product)
            .join(Inventory, Inventory.product_id == Product.id)
            .filter(Inventory.store_id == store.id, Inventory.quantity_on_hand >= 4, Product.price >= Decimal("99"))
            .first()
        )
        assert product is not None
        product_id = str(product.id)
        db.commit()
    token = customer_token
    address_id = client.get("/api/v1/addresses", headers=_auth(token)).json()[0]["id"]

    def place() -> object:
        client.delete("/api/v1/cart", headers=_auth(token))
        client.put("/api/v1/cart/items", headers=_auth(token), json={"product_id": product_id, "quantity": 1})
        return client.post(
            "/api/v1/orders",
            headers={**_auth(token), "Idempotency-Key": f"slot-{uuid.uuid4().hex}"},
            json={
                "address_id": address_id,
                "payment_method": "cod",
                "slot_start": start.isoformat(),
                "slot_end": end.isoformat(),
            },
        )

    first = place()
    assert first.status_code == 201, first.text
    second = place()
    assert second.status_code == 400, second.text
    assert second.json()["error"]["code"] == "slot_full"


def test_loyalty_earns_once_per_order(client: TestClient, customer_token: str) -> None:
    me = client.get("/api/v1/me", headers=_auth(customer_token)).json()
    with SessionLocal() as db:
        order = (
            db.query(Order)
            .filter(Order.user_id == uuid.UUID(me["user_id"]), Order.status != "cancelled")
            .first()
        )
        assert order is not None
        order.status = "delivered"
        earn_loyalty(db, order)
        db.commit()
        once = loyalty_points(db, order.user_id)
        earn_loyalty(db, order)
        db.commit()
        twice = loyalty_points(db, order.user_id)
    assert twice == once
    assert once > 0


def test_gift_flag_is_stored(client: TestClient, customer_token: str) -> None:
    with SessionLocal() as db:
        user = db.query(User).filter(User.email == "customer@demo.quickcart.local").one()
        store = db.query(Store).filter(Store.code == "QC-KOR").one()
        product = (
            db.query(Product)
            .join(Inventory, Inventory.product_id == Product.id)
            .filter(Inventory.store_id == store.id, Inventory.quantity_on_hand >= 2, Product.price >= Decimal("99"))
            .first()
        )
        assert product is not None
        product_id = str(product.id)
        _ = user
    client.delete("/api/v1/cart", headers=_auth(customer_token))
    client.put("/api/v1/cart/items", headers=_auth(customer_token), json={"product_id": product_id, "quantity": 1})
    address_id = client.get("/api/v1/addresses", headers=_auth(customer_token)).json()[0]["id"]
    placed = client.post(
        "/api/v1/orders",
        headers={**_auth(customer_token), "Idempotency-Key": f"gift-{uuid.uuid4().hex}"},
        json={
            "address_id": address_id,
            "payment_method": "cod",
            "is_gift": True,
            "gift_recipient_name": "Nila",
            "gift_message": "Welcome home",
        },
    )
    assert placed.status_code == 201, placed.text
    assert placed.json()["is_gift"] is True
    assert placed.json()["gift_recipient_name"] == "Nila"
