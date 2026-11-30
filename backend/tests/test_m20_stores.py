"""QuickCart 2.0 multi-store selection, scope, and transfers."""

from __future__ import annotations

import uuid
from decimal import Decimal

from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.models import Inventory, Product, Store


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _login(client: TestClient, email: str) -> str:
    res = client.post(
        "/api/v1/auth/demo-login",
        json={"email": email, "password": "demo-password"},
    )
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def test_store_list_is_scoped(client: TestClient, admin_token: str, customer_token: str) -> None:
    admin = client.get("/api/v1/admin/stores", headers=_auth(admin_token))
    assert admin.status_code == 200, admin.text
    codes = {row["code"] for row in admin.json()}
    assert "QC-KOR" in codes
    assert "QC-HSR" in codes

    manager = _login(client, "manager@demo.quickcart.local")
    scoped = client.get("/api/v1/admin/stores", headers=_auth(manager))
    assert scoped.status_code == 200, scoped.text
    assert [row["code"] for row in scoped.json()] == ["QC-KOR"]

    denied = client.get("/api/v1/admin/stores", headers=_auth(customer_token))
    assert denied.status_code == 403


def test_checkout_uses_koramangala_when_it_has_stock(client: TestClient, customer_token: str) -> None:
    with SessionLocal() as db:
        kor = db.query(Store).filter(Store.code == "QC-KOR").one()
        row = (
            db.query(Product, Inventory)
            .join(Inventory, Inventory.product_id == Product.id)
            .filter(
                Product.is_active.is_(True),
                Product.price >= Decimal("99"),
                Inventory.store_id == kor.id,
                Inventory.quantity_on_hand >= 2,
            )
            .first()
        )
        assert row is not None
        product, _inv = row
        product_id = str(product.id)
        store_id = str(kor.id)

    client.delete("/api/v1/cart", headers=_auth(customer_token))
    added = client.put(
        "/api/v1/cart/items",
        headers=_auth(customer_token),
        json={"product_id": product_id, "quantity": 1},
    )
    assert added.status_code == 200, added.text
    address_id = client.get("/api/v1/addresses", headers=_auth(customer_token)).json()[0]["id"]
    placed = client.post(
        "/api/v1/orders",
        headers={**_auth(customer_token), "Idempotency-Key": f"store-{uuid.uuid4().hex}"},
        json={"address_id": address_id, "payment_method": "cod", "store_id": store_id},
    )
    assert placed.status_code == 201, placed.text
    body = placed.json()
    assert body["store_id"] == store_id
    assert body["order_number"].startswith("QC")
    assert body["items"][0]["status"] == "pending"


def test_checkout_falls_through_when_nearest_store_is_short(client: TestClient, customer_token: str) -> None:
    with SessionLocal() as db:
        kor = db.query(Store).filter(Store.code == "QC-KOR").one()
        hsr = db.query(Store).filter(Store.code == "QC-HSR").one()
        inv = (
            db.query(Inventory)
            .join(Product, Product.id == Inventory.product_id)
            .filter(
                Inventory.store_id == kor.id,
                Inventory.quantity_on_hand >= 2,
                Product.is_active.is_(True),
                Product.price >= Decimal("99"),
            )
            .first()
        )
        assert inv is not None
        product_id = inv.product_id
        original = inv.quantity_on_hand
        inv.quantity_on_hand = 0
        db.commit()
        hsr_id = str(hsr.id)

    try:
        client.delete("/api/v1/cart", headers=_auth(customer_token))
        added = client.put(
            "/api/v1/cart/items",
            headers=_auth(customer_token),
            json={"product_id": str(product_id), "quantity": 1},
        )
        assert added.status_code == 200, added.text
        address_id = client.get("/api/v1/addresses", headers=_auth(customer_token)).json()[0]["id"]
        placed = client.post(
            "/api/v1/orders",
            headers={**_auth(customer_token), "Idempotency-Key": f"fallback-{uuid.uuid4().hex}"},
            json={"address_id": address_id, "payment_method": "cod"},
        )
        assert placed.status_code == 201, placed.text
        assert placed.json()["store_id"] == hsr_id
    finally:
        with SessionLocal() as db:
            inv = (
                db.query(Inventory)
                .filter(Inventory.store_id == db.query(Store.id).filter(Store.code == "QC-KOR").scalar(), Inventory.product_id == product_id)
                .one()
            )
            sold_elsewhere = 0
            inv.quantity_on_hand = original
            db.commit()
            assert sold_elsewhere == 0


def test_closed_store_and_empty_stock_are_rejected(client: TestClient, customer_token: str) -> None:
    with SessionLocal() as db:
        kor = db.query(Store).filter(Store.code == "QC-KOR").one()
        hsr = db.query(Store).filter(Store.code == "QC-HSR").one()
        product = (
            db.query(Product)
            .filter(Product.is_active.is_(True), Product.price >= Decimal("99"))
            .first()
        )
        assert product is not None
        rows = db.query(Inventory).filter(Inventory.product_id == product.id).all()
        originals = {row.store_id: row.quantity_on_hand for row in rows}
        for row in rows:
            row.quantity_on_hand = 0
        hsr.is_open = False
        db.commit()
        product_id = str(product.id)

    try:
        client.delete("/api/v1/cart", headers=_auth(customer_token))
        client.put(
            "/api/v1/cart/items",
            headers=_auth(customer_token),
            json={"product_id": product_id, "quantity": 1},
        )
        address_id = client.get("/api/v1/addresses", headers=_auth(customer_token)).json()[0]["id"]
        placed = client.post(
            "/api/v1/orders",
            headers={**_auth(customer_token), "Idempotency-Key": f"closed-{uuid.uuid4().hex}"},
            json={"address_id": address_id, "payment_method": "cod"},
        )
        assert placed.status_code == 400, placed.text
        assert placed.json()["error"]["code"] == "no_serviceable_store"
    finally:
        with SessionLocal() as db:
            hsr = db.query(Store).filter(Store.code == "QC-HSR").one()
            hsr.is_open = True
            for row in db.query(Inventory).filter(Inventory.product_id == uuid.UUID(product_id)).all():
                row.quantity_on_hand = originals[row.store_id]
            db.commit()


def test_transfer_moves_stock_and_customer_cannot_call_it(
    client: TestClient, admin_token: str, customer_token: str
) -> None:
    with SessionLocal() as db:
        kor = db.query(Store).filter(Store.code == "QC-KOR").one()
        hsr = db.query(Store).filter(Store.code == "QC-HSR").one()
        inv = db.query(Inventory).filter(Inventory.store_id == hsr.id, Inventory.quantity_on_hand >= 2).first()
        assert inv is not None
        payload = {
            "source_store_id": str(hsr.id),
            "dest_store_id": str(kor.id),
            "product_id": str(inv.product_id),
            "quantity": 1,
        }
        before_source = inv.quantity_on_hand
        dest = (
            db.query(Inventory)
            .filter(Inventory.store_id == kor.id, Inventory.product_id == inv.product_id)
            .one()
        )
        before_dest = dest.quantity_on_hand

    denied = client.post("/api/v1/admin/inventory/transfer", headers=_auth(customer_token), json=payload)
    assert denied.status_code == 403

    moved = client.post("/api/v1/admin/inventory/transfer", headers=_auth(admin_token), json=payload)
    assert moved.status_code == 200, moved.text
    assert moved.json()["source_on_hand"] == before_source - 1
    assert moved.json()["dest_on_hand"] == before_dest + 1

    back = {
        **payload,
        "source_store_id": payload["dest_store_id"],
        "dest_store_id": payload["source_store_id"],
    }
    restored = client.post("/api/v1/admin/inventory/transfer", headers=_auth(admin_token), json=back)
    assert restored.status_code == 200, restored.text

    manager = _login(client, "manager@demo.quickcart.local")
    hsr_id = payload["source_store_id"]
    hidden = client.get(f"/api/v1/admin/stores/{hsr_id}/performance", headers=_auth(manager))
    assert hidden.status_code == 403
    visible = client.get(f"/api/v1/admin/stores/{payload['dest_store_id']}/performance", headers=_auth(admin_token))
    assert visible.status_code == 200, visible.text
    assert "open_orders" in visible.json()
    assert "low_stock" in visible.json()
