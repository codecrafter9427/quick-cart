"""The only writer of refund ledger rows and payment.refunded_amount."""

from __future__ import annotations

import uuid
from decimal import Decimal

from fastapi import status
from sqlalchemy.orm import Session

from app.errors import http_error
from app.models import Payment, RefundLedgerEntry
from app.models.enums import PaymentStatus
from app.services.audit import record_audit
from app.services.pricing import money


def refund_payment(
    db: Session,
    *,
    payment: Payment,
    amount: Decimal,
    reason: str,
    actor_user_id: uuid.UUID | None,
) -> RefundLedgerEntry:
    amount = money(Decimal(amount))
    if amount <= 0:
        raise http_error(status.HTTP_400_BAD_REQUEST, "refund_amount", "Refund amount must be positive")
    if payment.status != PaymentStatus.CAPTURED.value:
        raise http_error(
            status.HTTP_400_BAD_REQUEST,
            "payment_not_captured",
            "Only a captured payment can be refunded",
            {"status": payment.status},
        )
    already = money(Decimal(payment.refunded_amount or 0))
    remaining = money(Decimal(payment.amount) - already)
    if amount > remaining:
        raise http_error(
            status.HTTP_400_BAD_REQUEST,
            "refund_exceeds_captured",
            "Refund is larger than the amount still captured",
            {"remaining": str(remaining)},
        )
    payment.refunded_amount = money(already + amount)
    if payment.refunded_amount >= money(Decimal(payment.amount)):
        payment.status = PaymentStatus.REFUNDED.value
    entry = RefundLedgerEntry(
        payment_id=payment.id,
        order_id=payment.order_id,
        amount=amount,
        reason=reason,
        actor_user_id=actor_user_id,
    )
    db.add(entry)
    if payment.method == "wallet":
        from app.models import Order
        from app.services.experience import credit_wallet

        owner = db.query(Order.user_id).filter(Order.id == payment.order_id).one()
        credit_wallet(db, user_id=owner[0], amount=amount, entry_type="refund", order_id=payment.order_id)
    record_audit(
        db,
        actor_user_id=actor_user_id,
        action="payment.refunded",
        entity_type="payment",
        entity_id=payment.id,
        details={"amount": str(amount), "reason": reason, "order_id": str(payment.order_id)},
    )
    return entry
