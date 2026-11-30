"""Store browse scope and picker line workflow."""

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


def _place(client: TestClient, token: str) -> dict:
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
    client.delete("/api/v1/cart", headers=_auth(token))
    added = client.put(
        "/api/v1/cart/items",
        headers=_auth(token),
        json={"product_id": product_id, "quantity": 1},
    )
    assert added.status_code == 200, added.text
    address_id = client.get("/api/v1/addresses", headers=_auth(token)).json()[0]["id"]
    placed = client.post(
        "/api/v1/orders",
        headers={**_auth(token), "Idempotency-Key": f"pick-{uuid.uuid4().hex}"},
        json={"address_id": address_id, "payment_method": "simulated_online"},
    )
    assert placed.status_code == 201, placed.text
    return placed.json()


def test_product_stock_follows_the_requested_store(client: TestClient, customer_token: str) -> None:
    with SessionLocal() as db:
        kor = db.query(Store).filter(Store.code == "QC-KOR").one()
        hsr = db.query(Store).filter(Store.code == "QC-HSR").one()
        inv = (
            db.query(Inventory)
            .filter(Inventory.store_id == hsr.id, Inventory.quantity_on_hand > 0)
            .first()
        )
        assert inv is not None
        product_id = str(inv.product_id)
        original = inv.quantity_on_hand
        inv.quantity_on_hand = 0
        db.commit()
        kor_id = str(kor.id)
        hsr_id = str(hsr.id)
    try:
        at_hsr = client.get(
            f"/api/v1/products/{product_id}",
            headers=_auth(customer_token),
            params={"store_id": hsr_id},
        )
        at_kor = client.get(
            f"/api/v1/products/{product_id}",
            headers=_auth(customer_token),
            params={"store_id": kor_id},
        )
        assert at_hsr.status_code == 200, at_hsr.text
        assert at_hsr.json()["available_quantity"] == 0
        assert at_kor.status_code == 200, at_kor.text
        assert at_kor.json()["available_quantity"] > 0
        home = client.get("/api/v1/home", headers=_auth(customer_token), params={"store_id": hsr_id})
        assert home.status_code == 200, home.text
        assert home.json()["store"]["code"] == "QC-HSR"
    finally:
        with SessionLocal() as db:
            inv = (
                db.query(Inventory)
                .filter(Inventory.store_id == db.query(Store.id).filter(Store.code == "QC-HSR").scalar())
                .filter(Inventory.product_id == uuid.UUID(product_id))
                .one()
            )
            inv.quantity_on_hand = original
            db.commit()


def test_manager_inventory_is_limited_to_assigned_store(client: TestClient) -> None:
    token = _login(client, "manager@demo.quickcart.local")
    res = client.get("/api/v1/admin/inventory", headers=_auth(token))
    assert res.status_code == 200, res.text
    store_ids = {row["store_id"] for row in res.json()}
    with SessionLocal() as db:
        kor = str(db.query(Store).filter(Store.code == "QC-KOR").one().id)
    assert store_ids == {kor}


def test_capacity_sends_the_order_to_the_other_open_store(client: TestClient, customer_token: str) -> None:
    with SessionLocal() as db:
        kor = db.query(Store).filter(Store.code == "QC-KOR").one()
        original = kor.capacity_orders
        kor.capacity_orders = 0
        db.commit()
    try:
        body = _place(client, customer_token)
        with SessionLocal() as db:
            hsr = db.query(Store).filter(Store.code == "QC-HSR").one()
            assert body["store_id"] == str(hsr.id)
    finally:
        with SessionLocal() as db:
            kor = db.query(Store).filter(Store.code == "QC-KOR").one()
            kor.capacity_orders = original
            db.commit()


def test_picker_packs_a_line_and_records_a_missing_line(client: TestClient, customer_token: str) -> None:
    picker = _login(client, "picker@demo.quickcart.local")
    first = _place(client, customer_token)
    started = client.post(f"/api/v1/picker/orders/{first['id']}/start", headers=_auth(picker))
    assert started.status_code == 200, started.text
    assert started.json()["status"] == "picking"
    item_id = started.json()["items"][0]["id"]
    picked = client.post(
        f"/api/v1/picker/orders/{first['id']}/lines/{item_id}",
        headers=_auth(picker),
        json={"action": "picked"},
    )
    assert picked.status_code == 200, picked.text
    assert picked.json()["items"][0]["status"] == "picked"
    packed = client.post(f"/api/v1/picker/orders/{first['id']}/pack", headers=_auth(picker))
    assert packed.status_code == 200, packed.text
    assert packed.json()["status"] == "packed"
    again = client.post(f"/api/v1/picker/orders/{first['id']}/pack", headers=_auth(picker))
    assert again.status_code == 200, again.text
    assert again.json()["status"] == "packed"

    second = _place(client, customer_token)
    client.post(f"/api/v1/picker/orders/{second['id']}/start", headers=_auth(picker))
    missing_id = second["items"][0]["id"]
    missing = client.post(
        f"/api/v1/picker/orders/{second['id']}/lines/{missing_id}",
        headers=_auth(picker),
        json={"action": "missing"},
    )
    assert missing.status_code == 200, missing.text
    packed_missing = client.post(f"/api/v1/picker/orders/{second['id']}/pack", headers=_auth(picker))
    assert packed_missing.status_code == 200, packed_missing.text
    assert packed_missing.json()["items"][0]["status"] == "missing"


def test_substitution_waits_for_the_customer(client: TestClient, customer_token: str) -> None:
    picker = _login(client, "picker@demo.quickcart.local")
    order = _place(client, customer_token)
    client.post(f"/api/v1/picker/orders/{order['id']}/start", headers=_auth(picker))
    item_id = order["items"][0]["id"]
    with SessionLocal() as db:
        other = (
            db.query(Product)
            .filter(Product.is_active.is_(True), Product.id != uuid.UUID(order["items"][0]["product_id"]))
            .first()
        )
        assert other is not None
        replacement = str(other.id)
    blocked = client.post(f"/api/v1/picker/orders/{order['id']}/pack", headers=_auth(picker))
    assert blocked.status_code == 400
    requested = client.post(
        f"/api/v1/picker/orders/{order['id']}/lines/{item_id}",
        headers=_auth(picker),
        json={"action": "substituted", "substituted_product_id": replacement},
    )
    assert requested.status_code == 200, requested.text
    assert requested.json()["items"][0]["status"] == "substitution_requested"
    still = client.post(f"/api/v1/picker/orders/{order['id']}/pack", headers=_auth(picker))
    assert still.status_code == 400
    assert still.json()["error"]["code"] == "substitution_pending"
    accepted = client.post(
        f"/api/v1/orders/{order['id']}/items/{item_id}/substitution",
        headers=_auth(customer_token),
        json={"decision": "accept"},
    )
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["items"][0]["status"] == "substitution_accepted"
    assert accepted.json()["items"][0]["unit_price"] == order["items"][0]["unit_price"]
    packed = client.post(f"/api/v1/picker/orders/{order['id']}/pack", headers=_auth(picker))
    assert packed.status_code == 200, packed.text
    assert packed.json()["status"] == "packed"


def test_picker_cannot_open_another_stores_order(client: TestClient, customer_token: str) -> None:
    picker = _login(client, "picker@demo.quickcart.local")
    with SessionLocal() as db:
        kor = db.query(Store).filter(Store.code == "QC-KOR").one()
        original = kor.capacity_orders
        kor.capacity_orders = 0
        db.commit()
    try:
        order = _place(client, customer_token)
    finally:
        with SessionLocal() as db:
            kor = db.query(Store).filter(Store.code == "QC-KOR").one()
            kor.capacity_orders = original
            db.commit()
    denied = client.post(f"/api/v1/picker/orders/{order['id']}/start", headers=_auth(picker))
    assert denied.status_code == 403, denied.text
