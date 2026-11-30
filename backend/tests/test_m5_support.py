"""Partial reprice, refund ledger, and support ticket visibility."""

from __future__ import annotations

import uuid
from decimal import Decimal

from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.models import Inventory, Order, Payment, Product, RefundLedgerEntry, Store
from app.models.enums import PaymentStatus
from app.services.pricing import compute_breakdown, money


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _login(client: TestClient, email: str) -> str:
    res = client.post("/api/v1/auth/demo-login", json={"email": email, "password": "demo-password"})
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
        headers={**_auth(token), "Idempotency-Key": f"m5-{uuid.uuid4().hex}"},
        json={"address_id": address_id, "payment_method": "simulated_online"},
    )
    assert placed.status_code == 201, placed.text
    return placed.json()


def test_partial_reprice_matches_fulfilled_lines(client: TestClient, customer_token: str) -> None:
    picker = _login(client, "picker@demo.quickcart.local")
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
    body = packed.json()
    expected = compute_breakdown(Decimal("0"), Decimal("0"))
    assert money(Decimal(body["subtotal"])) == expected.subtotal
    assert money(Decimal(body["delivery_fee"])) == expected.delivery_fee
    assert money(Decimal(body["tax_amount"])) == expected.tax_amount
    assert money(Decimal(body["total"])) == expected.total
    with SessionLocal() as db:
        payment = db.query(Payment).filter(Payment.order_id == uuid.UUID(order["id"])).one()
        rows = db.query(RefundLedgerEntry).filter(RefundLedgerEntry.payment_id == payment.id).all()
        assert len(rows) == 1
        assert rows[0].reason == "partial_fulfillment"
        assert payment.refunded_amount == rows[0].amount


def test_refund_endpoint_is_the_ledger_writer(client: TestClient, admin_token: str, customer_token: str) -> None:
    order = _place(client, customer_token)
    with SessionLocal() as db:
        payment = db.query(Payment).filter(Payment.order_id == uuid.UUID(order["id"])).one()
        assert payment.status == PaymentStatus.CAPTURED.value
        amount = str(money(Decimal(payment.amount) / 2))
    first = client.post(
        f"/api/v1/admin/orders/{order['id']}/refund",
        headers=_auth(admin_token),
        json={"amount": amount, "reason": "damaged_item"},
    )
    assert first.status_code == 200, first.text
    assert first.json()["ledger_count"] == 1
    too_much = client.post(
        f"/api/v1/admin/orders/{order['id']}/refund",
        headers=_auth(admin_token),
        json={"amount": order["total"], "reason": "damaged_item"},
    )
    assert too_much.status_code == 400
    assert too_much.json()["error"]["code"] == "refund_exceeds_captured"


def test_customer_cannot_see_another_ticket_or_internal_notes(client: TestClient, admin_token: str, customer_token: str) -> None:
    other = _login(client, "customer2@demo.quickcart.local")
    opened = client.post(
        "/api/v1/tickets",
        headers=_auth(customer_token),
        json={"category": "damaged_item", "subject": "Crushed biscuits", "body": "The pack was open."},
    )
    assert opened.status_code == 200, opened.text
    ticket_id = opened.json()["id"]
    note = client.post(
        f"/api/v1/admin/tickets/{ticket_id}/messages",
        headers=_auth(admin_token),
        json={"body": "Warehouse photo on file", "is_internal": True},
    )
    assert note.status_code == 200, note.text
    mine = client.get(f"/api/v1/tickets/{ticket_id}", headers=_auth(customer_token))
    assert mine.status_code == 200, mine.text
    assert all(message["is_internal"] is False for message in mine.json()["messages"])
    assert "Warehouse photo" not in str(mine.json())
    hidden = client.get(f"/api/v1/tickets/{ticket_id}", headers=_auth(other))
    assert hidden.status_code == 403
    listed = client.get("/api/v1/tickets", headers=_auth(other))
    assert ticket_id not in {row["id"] for row in listed.json()["items"]}
