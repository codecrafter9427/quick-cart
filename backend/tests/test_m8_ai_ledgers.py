"""AI reads ledgers and leaves stock, payments, orders, and refunds unchanged."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import func

from app.db.session import SessionLocal
from app.models import DeliveryAssignment, Inventory, Order, Payment, RefundLedgerEntry, TicketMessage
from app.services.rate_limit import ai_rate_limiter


def _snapshot() -> dict:
    with SessionLocal() as db:
        return {
            "stock": sorted((str(row.id), row.quantity_on_hand) for row in db.query(Inventory).all()),
            "refunded": str(db.query(func.coalesce(func.sum(Payment.refunded_amount), 0)).scalar()),
            "ledger": db.query(RefundLedgerEntry).count(),
            "orders": db.query(Order).count(),
            "assignments": db.query(DeliveryAssignment).count(),
            "messages": db.query(TicketMessage).count(),
        }


def test_ai_endpoints_do_not_mutate_ledgers(client: TestClient, admin_token: str, customer_token: str) -> None:
    ai_rate_limiter.reset()
    opened = client.post(
        "/api/v1/tickets",
        headers={"Authorization": f"Bearer {customer_token}"},
        json={"category": "damaged_item", "subject": "Warm milk", "body": "The pouch was warm."},
    )
    assert opened.status_code == 200, opened.text
    before = _snapshot()
    calls = [
        ("/api/v1/ai/recommendations", {}),
        ("/api/v1/ai/nl-search", {"query": "milk"}),
        ("/api/v1/ai/demand-forecast", {}),
        ("/api/v1/ai/delivery-workload", {}),
        ("/api/v1/ai/ticket-draft", {"ticket_id": opened.json()["id"]}),
    ]
    for path, payload in calls:
        token = customer_token if path.endswith("recommendations") or path.endswith("nl-search") else admin_token
        res = client.post(path, headers={"Authorization": f"Bearer {token}"}, json=payload)
        assert res.status_code == 200, res.text
        if path.endswith("ticket-draft") or path.endswith("demand-forecast"):
            assert res.json()["requires_confirmation"] is True
            assert res.json()["result"]["writes"] == []
    assert _snapshot() == before
