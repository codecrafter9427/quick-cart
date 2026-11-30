"""Picker queue, line updates, and customer substitution decisions."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import status
from sqlalchemy.orm import Session, joinedload

from app.errors import http_error
from app.models import Order, OrderItem, Payment, PickSession, Product
from app.models.enums import OrderStatus, PaymentStatus
from app.services.access import store_in_scope
from app.services.audit import record_audit
from app.services.order_fsm import advance_order_status
from app.services.pricing import apply_fulfilled_totals
from app.services.refunds import refund_payment

OPEN_PICK_STATUSES = (OrderStatus.CONFIRMED.value, OrderStatus.PICKING.value)
TERMINAL_LINE_STATUSES = frozenset(
    {"picked", "missing", "substitution_accepted", "substitution_rejected"}
)
SHORT_LINE_STATUSES = frozenset({"missing", "substitution_rejected"})


def _order_for_picker(db: Session, order_id: uuid.UUID) -> Order:
    order = (
        db.query(Order)
        .options(joinedload(Order.items))
        .filter(Order.id == order_id)
        .one_or_none()
    )
    if order is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "order_not_found", "Order not found")
    return order


def _require_scope(db: Session, *, user_id: uuid.UUID, role: str, store_id: uuid.UUID) -> None:
    if not store_in_scope(db, user_id=user_id, role=role, store_id=store_id):
        raise http_error(status.HTTP_403_FORBIDDEN, "forbidden", "Store is outside your access")


def list_queue(db: Session, *, user_id: uuid.UUID, role: str) -> list[Order]:
    from app.services.access import allowed_store_ids

    query = (
        db.query(Order)
        .options(joinedload(Order.items), joinedload(Order.payment))
        .filter(Order.status.in_(OPEN_PICK_STATUSES))
        .order_by(Order.placed_at)
    )
    allowed = allowed_store_ids(db, user_id=user_id, role=role)
    if allowed is not None:
        if not allowed:
            return []
        query = query.filter(Order.store_id.in_(allowed))
    seen: set[uuid.UUID] = set()
    orders: list[Order] = []
    for order in query.all():
        if order.id in seen:
            continue
        seen.add(order.id)
        orders.append(order)
    return orders


def _ensure_session(db: Session, *, order_id: uuid.UUID, user_id: uuid.UUID) -> None:
    open_session = (
        db.query(PickSession)
        .filter(PickSession.order_id == order_id, PickSession.packed_at.is_(None))
        .one_or_none()
    )
    if open_session is None:
        db.add(
            PickSession(
                order_id=order_id,
                picker_user_id=user_id,
                started_at=datetime.now(timezone.utc),
                lines_short=0,
            )
        )


def start_pick(db: Session, *, order_id: uuid.UUID, user_id: uuid.UUID, role: str) -> Order:
    order = _order_for_picker(db, order_id)
    _require_scope(db, user_id=user_id, role=role, store_id=order.store_id)
    if order.status == OrderStatus.PICKING.value:
        _ensure_session(db, order_id=order.id, user_id=user_id)
        return order
    if order.status != OrderStatus.CONFIRMED.value:
        raise http_error(
            status.HTTP_400_BAD_REQUEST,
            "invalid_status_transition",
            f"Cannot start picking from {order.status}",
        )
    _ensure_session(db, order_id=order.id, user_id=user_id)
    return advance_order_status(
        db,
        order_id=order.id,
        new_status=OrderStatus.PICKING.value,
        actor_user_id=user_id,
        actor_role=role if role == "picker" else "admin",
    )


def update_line(
    db: Session,
    *,
    order_id: uuid.UUID,
    item_id: uuid.UUID,
    user_id: uuid.UUID,
    role: str,
    action: str,
    substituted_product_id: uuid.UUID | None,
) -> Order:
    order = _order_for_picker(db, order_id)
    _require_scope(db, user_id=user_id, role=role, store_id=order.store_id)
    if order.status != OrderStatus.PICKING.value:
        raise http_error(status.HTTP_400_BAD_REQUEST, "not_picking", "Start picking before updating lines")
    item = next((row for row in order.items if row.id == item_id), None)
    if item is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "line_not_found", "Order line not found")

    if action == "picked":
        item.status = "picked"
        item.fulfilled_quantity = item.quantity
        item.substituted_product_id = None
    elif action == "missing":
        item.status = "missing"
        item.fulfilled_quantity = 0
        item.substituted_product_id = None
    elif action == "substituted":
        if substituted_product_id is None:
            raise http_error(status.HTTP_400_BAD_REQUEST, "substitute_required", "Choose a replacement product")
        replacement = (
            db.query(Product.id)
            .filter(Product.id == substituted_product_id, Product.is_active.is_(True))
            .one_or_none()
        )
        if replacement is None:
            raise http_error(status.HTTP_404_NOT_FOUND, "product_not_found", "Replacement product not found")
        item.status = "substitution_requested"
        item.fulfilled_quantity = 0
        item.substituted_product_id = substituted_product_id
    else:
        raise http_error(status.HTTP_400_BAD_REQUEST, "invalid_pick_action", "Action must be picked, missing, or substituted")

    record_audit(
        db,
        actor_user_id=user_id,
        action=f"pick.{action}",
        entity_type="order_item",
        entity_id=item.id,
        details={"order_id": str(order.id), "status": item.status},
    )
    return order


def pack_order(db: Session, *, order_id: uuid.UUID, user_id: uuid.UUID, role: str) -> Order:
    order = _order_for_picker(db, order_id)
    _require_scope(db, user_id=user_id, role=role, store_id=order.store_id)
    if order.status == OrderStatus.PACKED.value:
        return order
    if order.status != OrderStatus.PICKING.value:
        raise http_error(status.HTTP_400_BAD_REQUEST, "not_picking", "Order is not being picked")
    if any(item.status == "substitution_requested" for item in order.items):
        raise http_error(
            status.HTTP_400_BAD_REQUEST,
            "substitution_pending",
            "Customer has not answered a substitution",
        )
    if any(item.status not in TERMINAL_LINE_STATUSES for item in order.items):
        raise http_error(status.HTTP_400_BAD_REQUEST, "lines_open", "Every line must be picked, missing, or resolved")
    session = (
        db.query(PickSession)
        .filter(PickSession.order_id == order.id, PickSession.packed_at.is_(None))
        .one_or_none()
    )
    if session is not None:
        session.packed_at = datetime.now(timezone.utc)
        session.lines_short = sum(1 for item in order.items if item.status in SHORT_LINE_STATUSES)
    shrink = apply_fulfilled_totals(order)
    payment = db.query(Payment).filter(Payment.order_id == order.id).one_or_none()
    if shrink > 0 and payment is not None and payment.status == PaymentStatus.CAPTURED.value:
        refund_payment(
            db,
            payment=payment,
            amount=shrink,
            reason="partial_fulfillment",
            actor_user_id=user_id,
        )
    return advance_order_status(
        db,
        order_id=order.id,
        new_status=OrderStatus.PACKED.value,
        actor_user_id=user_id,
        actor_role=role if role == "picker" else "admin",
    )


def scan_barcode(
    db: Session,
    *,
    order_id: uuid.UUID,
    user_id: uuid.UUID,
    role: str,
    barcode: str,
) -> Order:
    code = barcode.strip()
    if not code:
        raise http_error(status.HTTP_400_BAD_REQUEST, "barcode_required", "Enter a barcode")
    product = db.query(Product).filter(Product.barcode == code, Product.is_active.is_(True)).one_or_none()
    if product is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "barcode_not_found", "No active product has that barcode")
    order = _order_for_picker(db, order_id)
    item = next((row for row in order.items if row.product_id == product.id), None)
    if item is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "line_not_found", "That product is not on this order")
    return update_line(
        db,
        order_id=order_id,
        item_id=item.id,
        user_id=user_id,
        role=role,
        action="picked",
        substituted_product_id=None,
    )


def pick_metrics(db: Session, *, user_id: uuid.UUID, role: str) -> dict:
    query = db.query(PickSession).filter(PickSession.packed_at.is_not(None))
    if role != "admin":
        query = query.filter(PickSession.picker_user_id == user_id)
    rows = query.all()
    durations = [
        (row.packed_at - row.started_at).total_seconds()
        for row in rows
        if row.packed_at is not None
    ]
    average = (sum(durations) / len(durations)) if durations else None
    return {
        "packed_sessions": len(rows),
        "lines_short": sum(row.lines_short for row in rows),
        "average_duration_seconds": average,
    }


def decide_substitution(
    db: Session,
    *,
    order_id: uuid.UUID,
    item_id: uuid.UUID,
    user_id: uuid.UUID,
    decision: str,
) -> OrderItem:
    order = _order_for_picker(db, order_id)
    if order.user_id != user_id:
        raise http_error(status.HTTP_403_FORBIDDEN, "forbidden", "Not your order")
    item = next((row for row in order.items if row.id == item_id), None)
    if item is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "line_not_found", "Order line not found")
    if item.status != "substitution_requested":
        raise http_error(status.HTTP_400_BAD_REQUEST, "no_substitution", "This line is not waiting on a substitution")
    if decision == "accept":
        item.status = "substitution_accepted"
        item.fulfilled_quantity = item.quantity
    elif decision == "reject":
        item.status = "substitution_rejected"
        item.fulfilled_quantity = 0
    else:
        raise http_error(status.HTTP_400_BAD_REQUEST, "invalid_decision", "Decision must be accept or reject")
    record_audit(
        db,
        actor_user_id=user_id,
        action=f"substitution.{decision}",
        entity_type="order_item",
        entity_id=item.id,
        details={"order_id": str(order.id)},
    )
    return item
