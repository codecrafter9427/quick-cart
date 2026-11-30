"""Pick metrics, barcode match, and delivery offer rules."""

from __future__ import annotations

import uuid
from decimal import Decimal

from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.models import DeliveryAssignment, DeliveryPartner, Inventory, Order, Product, Store, User
from app.models.enums import DeliveryAssignmentStatus, OrderStatus, PaymentStatus, UserRole
from app.services.order_fsm import ACTIVE_ASSIGNMENT_STATUSES


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _login(client: TestClient, email: str) -> str:
    res = client.post("/api/v1/auth/demo-login", json={"email": email, "password": "demo-password"})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def _place(client: TestClient, token: str, method: str = "simulated_online") -> dict:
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
        headers={**_auth(token), "Idempotency-Key": f"m22-{uuid.uuid4().hex}"},
        json={"address_id": address_id, "payment_method": method},
    )
    assert placed.status_code == 201, placed.text
    return placed.json()


def _pack(client: TestClient, admin_token: str, order: dict) -> None:
    status = order["status"]
    for step in ("confirmed", "picking", "packed"):
        if status == step:
            continue
        res = client.post(
            f"/api/v1/admin/orders/{order['id']}/status",
            headers=_auth(admin_token),
            json={"status": step},
        )
        assert res.status_code == 200, res.text
        status = step


def test_barcode_scan_marks_the_matching_line(client: TestClient, customer_token: str) -> None:
    picker = _login(client, "picker@demo.quickcart.local")
    order = _place(client, customer_token)
    product_id = uuid.UUID(order["items"][0]["product_id"])
    code = f"QC{uuid.uuid4().hex[:10]}"
    with SessionLocal() as db:
        product = db.query(Product).filter(Product.id == product_id).one()
        product.barcode = code
        db.commit()
    try:
        started = client.post(f"/api/v1/picker/orders/{order['id']}/start", headers=_auth(picker))
        assert started.status_code == 200, started.text
        scanned = client.post(
            f"/api/v1/picker/orders/{order['id']}/scan",
            headers=_auth(picker),
            json={"barcode": code},
        )
        assert scanned.status_code == 200, scanned.text
        assert scanned.json()["items"][0]["status"] == "picked"
        missing = client.post(
            f"/api/v1/picker/orders/{order['id']}/scan",
            headers=_auth(picker),
            json={"barcode": "does-not-exist"},
        )
        assert missing.status_code == 404
        assert missing.json()["error"]["code"] == "barcode_not_found"
    finally:
        with SessionLocal() as db:
            product = db.query(Product).filter(Product.id == product_id).one()
            product.barcode = None
            db.commit()


def test_pack_records_short_lines(client: TestClient, customer_token: str) -> None:
    picker = _login(client, "picker@demo.quickcart.local")
    before = client.get("/api/v1/picker/metrics", headers=_auth(picker))
    assert before.status_code == 200, before.text
    order = _place(client, customer_token)
    client.post(f"/api/v1/picker/orders/{order['id']}/start", headers=_auth(picker))
    item_id = order["items"][0]["id"]
    marked = client.post(
        f"/api/v1/picker/orders/{order['id']}/lines/{item_id}",
        headers=_auth(picker),
        json={"action": "missing"},
    )
    assert marked.status_code == 200, marked.text
    packed = client.post(f"/api/v1/picker/orders/{order['id']}/pack", headers=_auth(picker))
    assert packed.status_code == 200, packed.text
    after = client.get("/api/v1/picker/metrics", headers=_auth(picker))
    assert after.status_code == 200, after.text
    assert after.json()["packed_sessions"] >= before.json()["packed_sessions"] + 1
    assert after.json()["lines_short"] >= before.json()["lines_short"] + 1
    assert after.json()["average_duration_seconds"] is not None


def test_auto_assign_skips_an_unavailable_partner(
    client: TestClient, admin_token: str, customer_token: str
) -> None:
    order = _place(client, customer_token)
    _pack(client, admin_token, order)
    with SessionLocal() as db:
        rider = db.query(User).filter(User.email == "rider@demo.quickcart.local").one()
        partner = db.query(DeliveryPartner).filter(DeliveryPartner.user_id == rider.id).one()
        partner.is_available = False
        other_user = db.query(User).filter(User.email == "rider2@demo.quickcart.local").one()
        other = db.query(DeliveryPartner).filter(DeliveryPartner.user_id == other_user.id).one()
        held = (
            db.query(DeliveryAssignment)
            .filter(
                DeliveryAssignment.partner_id == other.id,
                DeliveryAssignment.status.in_(ACTIVE_ASSIGNMENT_STATUSES),
            )
            .all()
        )
        previous = [(row.id, row.status) for row in held]
        for row in held:
            row.status = DeliveryAssignmentStatus.REJECTED.value
        db.commit()
        blocked_id = str(partner.id)
    try:
        offered = client.post(f"/api/v1/admin/orders/{order['id']}/auto-assign", headers=_auth(admin_token))
        assert offered.status_code == 200, offered.text
        assert offered.json()["partner_id"] != blocked_id
        assert offered.json()["eta_minutes"] is not None
    finally:
        with SessionLocal() as db:
            rider = db.query(User).filter(User.email == "rider@demo.quickcart.local").one()
            partner = db.query(DeliveryPartner).filter(DeliveryPartner.user_id == rider.id).one()
            partner.is_available = True
            for assignment_id, status in previous:
                row = db.query(DeliveryAssignment).filter(DeliveryAssignment.id == assignment_id).one()
                row.status = status
            db.commit()


def test_failed_delivery_does_not_capture_cod(
    client: TestClient, admin_token: str, customer_token: str, partner_token: str
) -> None:
    order = _place(client, customer_token, method="cod")
    _pack(client, admin_token, order)
    with SessionLocal() as db:
        rider = db.query(User).filter(
            User.email == "rider@demo.quickcart.local",
            User.role == UserRole.DELIVERY_PARTNER.value,
        ).one()
        partner = db.query(DeliveryPartner).filter(DeliveryPartner.user_id == rider.id).one()
        partner_id = str(partner.id)
    assigned = client.post(
        f"/api/v1/admin/orders/{order['id']}/assign",
        headers=_auth(admin_token),
        json={"partner_id": partner_id},
    )
    assert assigned.status_code == 200, assigned.text
    assignment_id = assigned.json()["assignment_id"]
    accepted = client.post(f"/api/v1/delivery/assignments/{assignment_id}/accept", headers=_auth(partner_token))
    assert accepted.status_code == 200, accepted.text
    located = client.post(
        f"/api/v1/delivery/assignments/{assignment_id}/status",
        headers=_auth(partner_token),
        json={"status": "picked_up", "lat": "12.9300", "lng": "77.6200"},
    )
    assert located.status_code == 200, located.text
    failed = client.post(
        f"/api/v1/delivery/assignments/{assignment_id}/fail",
        headers=_auth(partner_token),
        json={"reason": "customer_unreachable"},
    )
    assert failed.status_code == 200, failed.text
    assert failed.json()["status"] == DeliveryAssignmentStatus.FAILED.value
    with SessionLocal() as db:
        saved = db.query(Order).filter(Order.id == uuid.UUID(order["id"])).one()
        assert saved.status == OrderStatus.PACKED.value
        assert saved.payment is not None
        assert saved.payment.status == PaymentStatus.PENDING.value
    tracking = client.get(f"/api/v1/orders/{order['id']}/tracking", headers=_auth(customer_token))
    assert tracking.status_code == 200, tracking.text
    assert any(event["is_simulated"] is False for event in tracking.json()["events"])


def test_batch_sequences_two_packed_orders(client: TestClient, admin_token: str, customer_token: str) -> None:
    first = _place(client, customer_token)
    second = _place(client, customer_token)
    _pack(client, admin_token, first)
    _pack(client, admin_token, second)
    with SessionLocal() as db:
        rider = db.query(User).filter(User.email == "rider3@demo.quickcart.local").one()
        partner = db.query(DeliveryPartner).filter(DeliveryPartner.user_id == rider.id).one()
        partner_id = str(partner.id)
        held = (
            db.query(DeliveryAssignment)
            .filter(
                DeliveryAssignment.partner_id == partner.id,
                DeliveryAssignment.status.in_(ACTIVE_ASSIGNMENT_STATUSES),
            )
            .all()
        )
        previous = [(row.id, row.status) for row in held]
        for row in held:
            row.status = DeliveryAssignmentStatus.REJECTED.value
        db.commit()
    try:
        batched = client.post(
            "/api/v1/admin/deliveries/batch",
            headers=_auth(admin_token),
            json={"partner_id": partner_id, "order_ids": [first["id"], second["id"]]},
        )
        assert batched.status_code == 200, batched.text
        items = batched.json()["items"]
        assert [row["route_sequence"] for row in items] == [1, 2]
        assert batched.json()["batch_id"]
    finally:
        with SessionLocal() as db:
            for assignment_id, status in previous:
                row = db.query(DeliveryAssignment).filter(DeliveryAssignment.id == assignment_id).one()
                row.status = status
            db.commit()
