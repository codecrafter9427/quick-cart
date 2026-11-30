"""M3 order FSM, delivery partner flows, tracking (requires migrate + seed)."""

from __future__ import annotations

import uuid
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models import DeliveryAssignment, DeliveryPartner, Order, User
from app.models.enums import UserRole
from app.models.enums import DeliveryAssignmentStatus, OrderStatus, PaymentStatus


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _find_packed_order(db: Session) -> Order | None:
    return db.query(Order).filter(Order.status == OrderStatus.PACKED.value).first()


def _find_confirmed_order(db: Session) -> Order | None:
    return db.query(Order).filter(Order.status == OrderStatus.CONFIRMED.value).first()


def test_fsm_invalid_transition(client: TestClient, admin_token: str) -> None:
    with SessionLocal() as db:
        order = db.query(Order).filter(Order.status == OrderStatus.PLACED.value).first()
        assert order is not None
        oid = order.id

    res = client.post(
        f"/api/v1/admin/orders/{oid}/status",
        headers=_auth(admin_token),
        json={"status": "delivered"},
    )
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "invalid_status_transition"


def test_admin_advance_confirmed_to_packed(client: TestClient, admin_token: str) -> None:
    with SessionLocal() as db:
        order = _find_confirmed_order(db)
        assert order is not None
        oid = order.id

    res = client.post(
        f"/api/v1/admin/orders/{oid}/status",
        headers=_auth(admin_token),
        json={"status": "picking"},
    )
    assert res.status_code == 200, res.text
    assert res.json()["status"] == "picking"

    res2 = client.post(
        f"/api/v1/admin/orders/{oid}/status",
        headers=_auth(admin_token),
        json={"status": "packed"},
    )
    assert res2.status_code == 200, res.text
    assert res2.json()["status"] == "packed"


def test_assign_unavailable_partner_fails(client: TestClient, admin_token: str) -> None:
    with SessionLocal() as db:
        order = _find_packed_order(db)
        assert order is not None
        partner = db.query(DeliveryPartner).filter(DeliveryPartner.is_available.is_(False)).first()
        if partner is None:
            partner = db.query(DeliveryPartner).first()
            assert partner is not None
            partner.is_available = False
            db.commit()
        partner_id = partner.id
        order_id = order.id

    res = client.post(
        f"/api/v1/admin/orders/{order_id}/assign",
        headers=_auth(admin_token),
        json={"partner_id": str(partner_id)},
    )
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "partner_unavailable"

    with SessionLocal() as db:
        p = db.query(DeliveryPartner).filter(DeliveryPartner.id == partner_id).one()
        p.is_available = True
        db.commit()


def _rider_partner_id() -> uuid.UUID:
    with SessionLocal() as db:
        user = (
            db.query(User)
            .filter(User.email == "rider@demo.quickcart.local", User.role == UserRole.DELIVERY_PARTNER.value)
            .one()
        )
        partner = db.query(DeliveryPartner).filter(DeliveryPartner.user_id == user.id).one()
        return partner.id


def test_full_delivery_flow_cod_captured(
    client: TestClient,
    admin_token: str,
    partner_token: str,
    customer_token: str,
) -> None:
    partner_id = _rider_partner_id()
    with SessionLocal() as db:
        order = (
            db.query(Order)
            .filter(Order.status == OrderStatus.PACKED.value)
            .order_by(Order.placed_at.desc())
            .first()
        )
        need_advance = order is None
        if need_advance:
            confirmed = _find_confirmed_order(db)
            assert confirmed is not None
            oid = confirmed.id
        else:
            oid = order.id

    if need_advance:
        client.post(
            f"/api/v1/admin/orders/{oid}/status",
            headers=_auth(admin_token),
            json={"status": "picking"},
        )
        client.post(
            f"/api/v1/admin/orders/{oid}/status",
            headers=_auth(admin_token),
            json={"status": "packed"},
        )

    assign = client.post(
        f"/api/v1/admin/orders/{oid}/assign",
        headers=_auth(admin_token),
        json={"partner_id": str(partner_id)},
    )
    assert assign.status_code == 200, assign.text
    assignment_id = assign.json()["assignment_id"]

    accept = client.post(
        f"/api/v1/delivery/assignments/{assignment_id}/accept",
        headers=_auth(partner_token),
    )
    assert accept.status_code == 200, accept.text

    pickup = client.post(
        f"/api/v1/delivery/assignments/{assignment_id}/status",
        headers=_auth(partner_token),
        json={"status": "picked_up"},
    )
    assert pickup.status_code == 200, pickup.text
    assert pickup.json()["order"]["status"] == "picked_up"

    ofd = client.post(
        f"/api/v1/delivery/assignments/{assignment_id}/status",
        headers=_auth(partner_token),
        json={"status": "out_for_delivery"},
    )
    assert ofd.status_code == 200, ofd.text

    deliver = client.post(
        f"/api/v1/delivery/assignments/{assignment_id}/status",
        headers=_auth(partner_token),
        json={"status": "delivered"},
    )
    assert deliver.status_code == 200, deliver.text
    assert deliver.json()["status"] == DeliveryAssignmentStatus.COMPLETED.value

    with SessionLocal() as db:
        order = db.query(Order).filter(Order.id == uuid.UUID(str(oid))).one()
        assert order.status == OrderStatus.DELIVERED.value
        assert order.payment is not None
        assert order.payment.status == PaymentStatus.CAPTURED.value

    tracking = client.get(f"/api/v1/orders/{oid}/tracking", headers=_auth(customer_token))
    assert tracking.status_code == 200, tracking.text
    data = tracking.json()
    assert data["is_simulated"] is True
    assert len(data["events"]) >= 1
    assert all(e["is_simulated"] for e in data["events"])


def test_partner_reject_returns_order_to_packed(
    client: TestClient,
    admin_token: str,
    partner_token: str,
) -> None:
    with SessionLocal() as db:
        order = (
            db.query(Order)
            .filter(Order.status == OrderStatus.PACKED.value)
            .order_by(Order.placed_at.desc())
            .first()
        )
        if order is None:
            pytest_skip = True
        else:
            pytest_skip = False
            order_id = order.id
            partner_id = _rider_partner_id()

    if pytest_skip:
        return

    assign = client.post(
        f"/api/v1/admin/orders/{order_id}/assign",
        headers=_auth(admin_token),
        json={"partner_id": str(partner_id)},
    )
    if assign.status_code == 409:
        return
    assert assign.status_code == 200, assign.text
    assignment_id = assign.json()["assignment_id"]

    reject = client.post(
        f"/api/v1/delivery/assignments/{assignment_id}/reject",
        headers=_auth(partner_token),
    )
    assert reject.status_code == 200, reject.text
    assert reject.json()["order_status"] == "packed"
    assert reject.json()["assignment_status"] == "rejected"

    with SessionLocal() as db:
        kept = db.query(DeliveryAssignment).filter(DeliveryAssignment.id == uuid.UUID(assignment_id)).one()
        assert kept.status == DeliveryAssignmentStatus.REJECTED.value

    again = client.post(
        f"/api/v1/admin/orders/{order_id}/assign",
        headers=_auth(admin_token),
        json={"partner_id": str(partner_id)},
    )
    assert again.status_code == 200, again.text