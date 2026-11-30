"""QuickCart 1.1 business-rule tests. Requires migrated and seeded Postgres."""

from __future__ import annotations

import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.models import (
    AuditLog,
    Coupon,
    CouponRedemption,
    DeliveryPartner,
    Inventory,
    InventoryMovement,
    Order,
    Product,
    Store,
    User,
)
from app.models.enums import CouponDiscountType, PaymentStatus, UserRole


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _login(client: TestClient, email: str) -> str:
    res = client.post(
        "/api/v1/auth/demo-login",
        json={"email": email, "password": "demo-password"},
    )
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def _clear_cart(client: TestClient, token: str) -> None:
    client.delete("/api/v1/cart", headers=_auth(token))


def _address_id(client: TestClient, token: str) -> str:
    res = client.get("/api/v1/addresses", headers=_auth(token))
    assert res.status_code == 200 and res.json(), res.text
    return res.json()[0]["id"]


def _product_for_min_order() -> tuple[str, Decimal]:
    with SessionLocal() as db:
        kor = db.query(Store).filter(Store.code == "QC-KOR").one()
        row = (
            db.query(Product, Inventory)
            .join(Inventory, Inventory.product_id == Product.id)
            .filter(
                Product.is_active.is_(True),
                Product.price >= Decimal("99"),
                Inventory.store_id == kor.id,
                Inventory.quantity_on_hand >= 3,
            )
            .first()
        )
        assert row is not None, "need an in-stock product priced at least ₹99"
        product, _inv = row
        return str(product.id), product.price


def test_address_serviceability_ignores_client_flag(client: TestClient, customer_token: str) -> None:
    created = client.post(
        "/api/v1/addresses",
        headers=_auth(customer_token),
        json={
            "label": "Far",
            "line1": "1 Remote Road",
            "city": "Mumbai",
            "state": "Maharashtra",
            "postal_code": "400001",
            "is_serviceable": True,
        },
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["is_serviceable"] is False
    address_id = body["id"]

    near = client.post(
        "/api/v1/addresses",
        headers=_auth(customer_token),
        json={
            "label": "Near",
            "line1": "80 Feet Road",
            "city": "Bengaluru",
            "state": "Karnataka",
            "postal_code": "560034",
            "is_serviceable": False,
        },
    )
    assert near.status_code == 201, near.text
    assert near.json()["is_serviceable"] is True
    near_id = near.json()["id"]

    default = client.post(f"/api/v1/addresses/{near_id}/default", headers=_auth(customer_token))
    assert default.status_code == 200, default.text
    listed = client.get("/api/v1/addresses", headers=_auth(customer_token))
    defaults = [row for row in listed.json() if row["is_default"]]
    assert len(defaults) == 1
    assert defaults[0]["id"] == near_id

    with SessionLocal() as db:
        audit = (
            db.query(AuditLog)
            .filter(AuditLog.action == "address.default_set", AuditLog.entity_id == uuid.UUID(near_id))
            .one_or_none()
        )
        assert audit is not None

    client.delete(f"/api/v1/addresses/{address_id}", headers=_auth(customer_token))
    # Restore the seeded home address as default if it is still present.
    home = next((row for row in listed.json() if row["label"] == "Home"), None)
    if home is not None:
        client.post(f"/api/v1/addresses/{home['id']}/default", headers=_auth(customer_token))
    client.delete(f"/api/v1/addresses/{near_id}", headers=_auth(customer_token))


def test_coupon_usage_limit(client: TestClient, customer_token: str) -> None:
    code = f"ONCE{uuid.uuid4().hex[:6].upper()}"
    now = datetime.now(timezone.utc)
    with SessionLocal() as db:
        coupon = Coupon(
            code=code,
            description="1.1 limit test",
            discount_type=CouponDiscountType.FIXED.value,
            discount_value=Decimal("10"),
            min_order_amount=Decimal("99"),
            max_discount=Decimal("10"),
            starts_at=now - timedelta(days=1),
            ends_at=now + timedelta(days=2),
            is_active=True,
            usage_limit=1,
        )
        db.add(coupon)
        db.commit()
        coupon_id = coupon.id

    product_id, _price = _product_for_min_order()
    _clear_cart(client, customer_token)
    put = client.put(
        "/api/v1/cart/items",
        headers=_auth(customer_token),
        json={"product_id": product_id, "quantity": 1},
    )
    assert put.status_code == 200, put.text
    address_id = _address_id(client, customer_token)
    first = client.post(
        "/api/v1/orders",
        headers={**_auth(customer_token), "Idempotency-Key": f"limit-a-{uuid.uuid4().hex}"},
        json={"address_id": address_id, "payment_method": "cod", "coupon_code": code},
    )
    assert first.status_code == 201, first.text

    _clear_cart(client, customer_token)
    client.put(
        "/api/v1/cart/items",
        headers=_auth(customer_token),
        json={"product_id": product_id, "quantity": 1},
    )
    second = client.post(
        "/api/v1/orders",
        headers={**_auth(customer_token), "Idempotency-Key": f"limit-b-{uuid.uuid4().hex}"},
        json={"address_id": address_id, "payment_method": "cod", "coupon_code": code},
    )
    assert second.status_code == 400, second.text
    assert second.json()["error"]["code"] == "coupon_usage_limit"

    with SessionLocal() as db:
        used = db.query(CouponRedemption).filter(CouponRedemption.coupon_id == coupon_id).count()
        assert used == 1


def test_idempotent_replay_does_not_create_second_order(client: TestClient, customer_token: str) -> None:
    product_id, _price = _product_for_min_order()
    _clear_cart(client, customer_token)
    client.put(
        "/api/v1/cart/items",
        headers=_auth(customer_token),
        json={"product_id": product_id, "quantity": 1},
    )
    address_id = _address_id(client, customer_token)
    key = f"replay-{uuid.uuid4().hex}"
    headers = {**_auth(customer_token), "Idempotency-Key": key}
    first = client.post(
        "/api/v1/orders",
        headers=headers,
        json={"address_id": address_id, "payment_method": "cod"},
    )
    assert first.status_code == 201, first.text
    second = client.post(
        "/api/v1/orders",
        headers=headers,
        json={"address_id": address_id, "payment_method": "simulated_online"},
    )
    assert second.status_code == 201, second.text
    assert second.json()["id"] == first.json()["id"]
    assert second.json()["payment"]["method"] == first.json()["payment"]["method"]
    with SessionLocal() as db:
        count = db.query(Order).filter(Order.idempotency_key == key).count()
        assert count == 1


def test_cancel_payment_states(client: TestClient, customer_token: str) -> None:
    product_id, _price = _product_for_min_order()
    address_id = _address_id(client, customer_token)

    def place(method: str) -> str:
        _clear_cart(client, customer_token)
        added = client.put(
            "/api/v1/cart/items",
            headers=_auth(customer_token),
            json={"product_id": product_id, "quantity": 1},
        )
        assert added.status_code == 200, added.text
        res = client.post(
            "/api/v1/orders",
            headers={**_auth(customer_token), "Idempotency-Key": f"pay-{uuid.uuid4().hex}"},
            json={"address_id": address_id, "payment_method": method},
        )
        assert res.status_code == 201, res.text
        return res.json()["id"]

    online_id = place("simulated_online")
    cancelled = client.post(f"/api/v1/orders/{online_id}/cancel", headers=_auth(customer_token))
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["payment"]["status"] == PaymentStatus.REFUNDED.value

    cod_id = place("cod")
    cancelled_cod = client.post(f"/api/v1/orders/{cod_id}/cancel", headers=_auth(customer_token))
    assert cancelled_cod.status_code == 200, cancelled_cod.text
    assert cancelled_cod.json()["payment"]["status"] == PaymentStatus.FAILED.value


def test_customer_cannot_cancel_another_customers_order(
    client: TestClient, customer_token: str
) -> None:
    other = _login(client, "customer2@demo.quickcart.local")
    product_id, _price = _product_for_min_order()
    _clear_cart(client, other)
    client.put(
        "/api/v1/cart/items",
        headers=_auth(other),
        json={"product_id": product_id, "quantity": 1},
    )
    address_id = _address_id(client, other)
    placed = client.post(
        "/api/v1/orders",
        headers={**_auth(other), "Idempotency-Key": f"other-{uuid.uuid4().hex}"},
        json={"address_id": address_id, "payment_method": "cod"},
    )
    assert placed.status_code == 201, placed.text
    denied = client.post(
        f"/api/v1/orders/{placed.json()['id']}/cancel",
        headers=_auth(customer_token),
    )
    assert denied.status_code == 403, denied.text


def test_inventory_adjust_requires_admin_and_writes_audit(
    client: TestClient, customer_token: str, admin_token: str
) -> None:
    with SessionLocal() as db:
        inv = db.query(Inventory).first()
        assert inv is not None
        store_id = str(inv.store_id)
        product_id = str(inv.product_id)
        before = inv.quantity_on_hand

    denied = client.post(
        "/api/v1/admin/inventory/adjust",
        headers=_auth(customer_token),
        json={"store_id": store_id, "product_id": product_id, "quantity_delta": 1, "reason": "count"},
    )
    assert denied.status_code == 403, denied.text

    adjusted = client.post(
        "/api/v1/admin/inventory/adjust",
        headers=_auth(admin_token),
        json={"store_id": store_id, "product_id": product_id, "quantity_delta": 1, "reason": "count"},
    )
    assert adjusted.status_code == 200, adjusted.text
    assert adjusted.json()["quantity_on_hand"] == before + 1
    assert "is_low_stock" in adjusted.json()

    with SessionLocal() as db:
        movement = (
            db.query(InventoryMovement)
            .filter(InventoryMovement.product_id == uuid.UUID(product_id), InventoryMovement.reason == "count")
            .order_by(InventoryMovement.created_at.desc())
            .first()
        )
        assert movement is not None
        assert movement.quantity_delta == 1
        audit = (
            db.query(AuditLog)
            .filter(AuditLog.action == "admin.inventory.adjusted")
            .order_by(AuditLog.created_at.desc())
            .first()
        )
        assert audit is not None

    listed = client.get(
        f"/api/v1/admin/inventory/movements?product_id={product_id}",
        headers=_auth(admin_token),
    )
    assert listed.status_code == 200, listed.text
    assert any(row["reason"] == "count" for row in listed.json())

    # Put the extra unit back so later stock checks stay close to the seed.
    client.post(
        "/api/v1/admin/inventory/adjust",
        headers=_auth(admin_token),
        json={"store_id": store_id, "product_id": product_id, "quantity_delta": -1, "reason": "count_revert"},
    )


def test_overlapping_checkouts_sell_last_unit_once(client: TestClient) -> None:
    customer_a = _login(client, "customer@demo.quickcart.local")
    customer_b = _login(client, "customer2@demo.quickcart.local")
    with SessionLocal() as db:
        kor = db.query(Store).filter(Store.code == "QC-KOR").one()
        row = (
            db.query(Product, Inventory)
            .join(Inventory, Inventory.product_id == Product.id)
            .filter(
                Product.is_active.is_(True),
                Product.price >= Decimal("99"),
                Inventory.store_id == kor.id,
            )
            .first()
        )
        assert row is not None
        product, inv = row
        product_id = str(product.id)
        store_id = inv.store_id
        originals = {
            other.store_id: other.quantity_on_hand
            for other in db.query(Inventory).filter(Inventory.product_id == product.id).all()
        }
        for other in db.query(Inventory).filter(Inventory.product_id == product.id).all():
            other.quantity_on_hand = 1 if other.store_id == kor.id else 0
        db.commit()

    def place(token: str) -> int:
        local = TestClient(client.app)
        _clear_cart(local, token)
        added = local.put(
            "/api/v1/cart/items",
            headers=_auth(token),
            json={"product_id": product_id, "quantity": 1},
        )
        if added.status_code != 200:
            return added.status_code
        address_id = _address_id(local, token)
        res = local.post(
            "/api/v1/orders",
            headers={**_auth(token), "Idempotency-Key": f"race-{uuid.uuid4().hex}"},
            json={"address_id": address_id, "payment_method": "cod"},
        )
        return res.status_code

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            codes = list(pool.map(place, (customer_a, customer_b)))
    finally:
        with SessionLocal() as db:
            sold = 1 if 201 in codes else 0
            rows = db.query(Inventory).filter(Inventory.product_id == uuid.UUID(product_id)).all()
            for inv in rows:
                restored = originals[inv.store_id]
                if inv.store_id == store_id:
                    restored -= sold
                inv.quantity_on_hand = max(0, restored)
            db.commit()

    assert sorted(codes) == [201, 400], codes


def test_core_journey_search_checkout_deliver(
    client: TestClient,
    customer_token: str,
    admin_token: str,
    partner_token: str,
) -> None:
    found = client.get(
        "/api/v1/search",
        headers=_auth(customer_token),
        params={"q": "a", "sort": "price_asc"},
    )
    assert found.status_code == 200, found.text
    assert found.json()["items"], found.text

    product_id, _price = _product_for_min_order()
    _clear_cart(client, customer_token)
    added = client.put(
        "/api/v1/cart/items",
        headers=_auth(customer_token),
        json={"product_id": product_id, "quantity": 1},
    )
    assert added.status_code == 200, added.text
    address_id = _address_id(client, customer_token)
    placed = client.post(
        "/api/v1/orders",
        headers={**_auth(customer_token), "Idempotency-Key": f"journey-{uuid.uuid4().hex}"},
        json={"address_id": address_id, "payment_method": "cod"},
    )
    assert placed.status_code == 201, placed.text
    order_id = placed.json()["id"]
    assert placed.json()["customer_name"]

    for status_name in ("confirmed", "picking", "packed"):
        advanced = client.post(
            f"/api/v1/admin/orders/{order_id}/status",
            headers=_auth(admin_token),
            json={"status": status_name},
        )
        assert advanced.status_code == 200, advanced.text
        assert advanced.json()["customer_name"]

    client.patch(
        "/api/v1/delivery/me/availability",
        headers=_auth(partner_token),
        json={"is_available": True},
    )
    with SessionLocal() as db:
        user = db.query(User).filter(User.email == "rider@demo.quickcart.local", User.role == UserRole.DELIVERY_PARTNER.value).one()
        partner = db.query(DeliveryPartner).filter(DeliveryPartner.user_id == user.id).one()
        partner_id = partner.id

    assigned = client.post(
        f"/api/v1/admin/orders/{order_id}/assign",
        headers=_auth(admin_token),
        json={"partner_id": str(partner_id)},
    )
    assert assigned.status_code == 200, assigned.text
    assignment_id = assigned.json()["assignment_id"]
    accepted = client.post(
        f"/api/v1/delivery/assignments/{assignment_id}/accept",
        headers=_auth(partner_token),
    )
    assert accepted.status_code == 200, accepted.text
    for step in ("picked_up", "out_for_delivery", "delivered"):
        moved = client.post(
            f"/api/v1/delivery/assignments/{assignment_id}/status",
            headers=_auth(partner_token),
            json={"status": step},
        )
        assert moved.status_code == 200, moved.text

    seen = client.get(f"/api/v1/orders/{order_id}", headers=_auth(customer_token))
    assert seen.status_code == 200, seen.text
    assert seen.json()["status"] == "delivered"
    assert seen.json()["payment"]["status"] == PaymentStatus.CAPTURED.value
