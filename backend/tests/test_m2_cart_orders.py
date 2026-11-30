"""M2 cart, pricing, checkout, and order tests (require migrate + seed)."""

from __future__ import annotations

import uuid
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models import Inventory, Product, Store


def _login_customer(client: TestClient) -> str:
    res = client.post(
        "/api/v1/auth/demo-login",
        json={"email": "customer@demo.quickcart.local", "password": "demo-password"},
    )
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _clear_cart(client: TestClient, token: str) -> None:
    client.delete("/api/v1/cart", headers=_auth(token))


def _get_default_address_id(client: TestClient, token: str) -> str:
    res = client.get("/api/v1/addresses", headers=_auth(token))
    assert res.status_code == 200, res.text
    return res.json()[0]["id"]


def _find_product_with_stock(min_available: int = 5) -> tuple[str, Decimal]:
    with SessionLocal() as db:
        store = db.query(Store).filter(Store.code == "QC-KOR").one()
        rows = (
            db.query(Inventory, Product)
            .join(Product, Product.id == Inventory.product_id)
            .filter(Inventory.store_id == store.id)
            .all()
        )
        for inv, product in rows:
            avail = inv.quantity_on_hand
            if avail >= min_available and product.is_active:
                return str(product.id), product.price
        raise AssertionError("no product with enough stock")


def _qty_to_meet_min_order(price: Decimal, *, min_subtotal: Decimal = Decimal("99")) -> int:
    """Quantity so price * qty meets server min order (avoid flaky cheap SKUs)."""
    if price <= 0:
        raise AssertionError("invalid product price")
    qty = int((min_subtotal / price).to_integral_value(rounding="ROUND_UP"))
    return max(qty, 1)


def test_cart_recalculates_server_price(client: TestClient) -> None:
    token = _login_customer(client)
    _clear_cart(client, token)
    product_id, price = _find_product_with_stock()

    res = client.put(
        "/api/v1/cart/items",
        headers=_auth(token),
        json={"product_id": product_id, "quantity": 2},
    )
    assert res.status_code == 200, res.text
    data = res.json()
    item = data["items"][0]
    assert Decimal(item["unit_price"]) == price
    assert Decimal(item["line_total"]) == price * 2
    assert Decimal(data["totals"]["subtotal"]) == price * 2


def test_min_order_not_met(client: TestClient) -> None:
    token = _login_customer(client)
    _clear_cart(client, token)
    product_id, price = _find_product_with_stock()
    if price >= Decimal("99"):
        with SessionLocal() as db:
            product = db.query(Product).filter(Product.id == uuid.UUID(product_id)).one()
            cheap = (
                db.query(Product)
                .filter(Product.is_active.is_(True), Product.price < Decimal("50"))
                .first()
            )
            assert cheap is not None
            product_id = str(cheap.id)

    client.put("/api/v1/cart/items", headers=_auth(token), json={"product_id": product_id, "quantity": 1})
    address_id = _get_default_address_id(client, token)
    key = f"pytest-min-{uuid.uuid4().hex}"
    res = client.post(
        "/api/v1/orders",
        headers={**_auth(token), "Idempotency-Key": key},
        json={"address_id": address_id, "payment_method": "cod"},
    )
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "min_order_not_met"


def test_coupon_preview_on_cart(client: TestClient) -> None:
    token = _login_customer(client)
    _clear_cart(client, token)
    product_id = None
    qty = 2
    with SessionLocal() as db:
        kor = db.query(Store).filter(Store.code == "QC-KOR").one()
        rows = (
            db.query(Inventory, Product)
            .join(Product, Product.id == Inventory.product_id)
            .filter(Inventory.store_id == kor.id)
            .all()
        )
        for inv, product in rows:
            if not product.is_active or product.price <= 0:
                continue
            needed = max(2, int(Decimal("320") / product.price) + 1)
            if inv.quantity_on_hand >= needed:
                product_id = str(product.id)
                qty = needed
                break
    assert product_id is not None, "no product with stock to reach the coupon minimum"
    added = client.put(
        "/api/v1/cart/items",
        headers=_auth(token),
        json={"product_id": product_id, "quantity": qty},
    )
    assert added.status_code == 200, added.text
    res = client.get("/api/v1/cart", headers=_auth(token), params={"coupon": "WELCOME50"})
    assert res.status_code == 200, res.text
    totals = res.json()["totals"]
    assert Decimal(totals["discount_amount"]) == Decimal("50.00")
    assert totals["coupon_code"] == "WELCOME50"


def test_place_order_decrements_stock(client: TestClient) -> None:
    token = _login_customer(client)
    _clear_cart(client, token)
    product_id, price = _find_product_with_stock(min_available=20)
    qty = _qty_to_meet_min_order(price)

    with SessionLocal() as db:
        store = db.query(Store).filter(Store.code == "QC-KOR").one()
        inv_before = (
            db.query(Inventory)
            .filter(Inventory.store_id == store.id, Inventory.product_id == uuid.UUID(product_id))
            .one()
        )
        qty_on_hand_before = inv_before.quantity_on_hand
        assert qty_on_hand_before >= qty

    client.put("/api/v1/cart/items", headers=_auth(token), json={"product_id": product_id, "quantity": qty})

    address_id = _get_default_address_id(client, token)
    key = f"pytest-order-{uuid.uuid4().hex}"
    res = client.post(
        "/api/v1/orders",
        headers={**_auth(token), "Idempotency-Key": key},
        json={"address_id": address_id, "payment_method": "simulated_online"},
    )
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["status"] == "confirmed"
    assert body["payment"]["status"] == "captured"
    assert body["store_id"] == str(store.id)

    with SessionLocal() as db:
        inv_after = (
            db.query(Inventory)
            .filter(Inventory.store_id == store.id, Inventory.product_id == uuid.UUID(product_id))
            .one()
        )
        assert inv_after.quantity_on_hand == qty_on_hand_before - body["items"][0]["quantity"]


def test_idempotency_returns_same_order(client: TestClient) -> None:
    token = _login_customer(client)
    _clear_cart(client, token)
    product_id, price = _find_product_with_stock(min_available=20)
    qty = _qty_to_meet_min_order(price)
    client.put("/api/v1/cart/items", headers=_auth(token), json={"product_id": product_id, "quantity": qty})
    address_id = _get_default_address_id(client, token)
    key = f"pytest-idem-{uuid.uuid4().hex}"

    headers = {**_auth(token), "Idempotency-Key": key}
    first = client.post(
        "/api/v1/orders",
        headers=headers,
        json={"address_id": address_id, "payment_method": "cod"},
    )
    assert first.status_code == 201, first.text
    second = client.post(
        "/api/v1/orders",
        headers=headers,
        json={"address_id": address_id, "payment_method": "cod"},
    )
    assert second.status_code == 201, second.text
    assert first.json()["id"] == second.json()["id"]


def test_cancel_restores_stock(client: TestClient) -> None:
    token = _login_customer(client)
    _clear_cart(client, token)
    product_id, price = _find_product_with_stock(min_available=25)
    qty = _qty_to_meet_min_order(price)
    client.put("/api/v1/cart/items", headers=_auth(token), json={"product_id": product_id, "quantity": qty})
    address_id = _get_default_address_id(client, token)
    key = f"pytest-cancel-{uuid.uuid4().hex}"

    with SessionLocal() as db:
        store = db.query(Store).filter(Store.code == "QC-KOR").one()
        inv_before = (
            db.query(Inventory)
            .filter(Inventory.store_id == store.id, Inventory.product_id == uuid.UUID(product_id))
            .one()
        )
        before = inv_before.quantity_on_hand

    placed = client.post(
        "/api/v1/orders",
        headers={**_auth(token), "Idempotency-Key": key},
        json={"address_id": address_id, "payment_method": "simulated_online"},
    )
    assert placed.status_code == 201, placed.text
    order_id = placed.json()["id"]
    ordered_qty = placed.json()["items"][0]["quantity"]

    cancel = client.post(f"/api/v1/orders/{order_id}/cancel", headers=_auth(token))
    assert cancel.status_code == 200, cancel.text
    assert cancel.json()["status"] == "cancelled"

    with SessionLocal() as db:
        inv_after = (
            db.query(Inventory)
            .filter(Inventory.store_id == store.id, Inventory.product_id == uuid.UUID(product_id))
            .one()
        )
        assert inv_after.quantity_on_hand == before - ordered_qty + ordered_qty


def test_insufficient_stock_rejected(client: TestClient) -> None:
    token = _login_customer(client)
    _clear_cart(client, token)

    with SessionLocal() as db:
        kor = db.query(Store).filter(Store.code == "QC-KOR").one()
        low = (
            db.query(Inventory, Product)
            .join(Product, Product.id == Inventory.product_id)
            .filter(Product.is_active.is_(True), Inventory.store_id == kor.id, Inventory.quantity_on_hand > 0)
            .first()
        )
        assert low is not None, "seed should include an in-stock SKU"
        inv, product = low
        product_id = str(product.id)
        highest = (
            db.query(Inventory.quantity_on_hand)
            .filter(Inventory.product_id == product.id)
            .order_by(Inventory.quantity_on_hand.desc())
            .first()
        )
        qty = int(highest[0]) + 1

    client.put("/api/v1/cart/items", headers=_auth(token), json={"product_id": product_id, "quantity": qty})
    address_id = _get_default_address_id(client, token)
    res = client.post(
        "/api/v1/orders",
        headers={**_auth(token), "Idempotency-Key": f"pytest-oos-{uuid.uuid4().hex}"},
        json={"address_id": address_id, "payment_method": "cod"},
    )
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "no_serviceable_store"