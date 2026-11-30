"""Transactional order create, cancel, idempotency."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from fastapi import status
from sqlalchemy.orm import Session, joinedload

from app.config import Settings, get_settings
from app.errors import http_error
from app.models import (
    Address,
    CouponRedemption,
    DeliveryAssignment,
    IdempotencyRecord,
    Order,
    OrderItem,
    Payment,
    Product,
)
from app.models.enums import OrderStatus, PaymentMethod, PaymentStatus, UserRole
from app.services.audit import record_audit
from app.services.order_fsm import ACTIVE_ASSIGNMENT_STATUSES, assert_cancellable
from app.services.cart import build_cart_snapshot, clear_cart, get_or_create_cart
from app.services.inventory import decrement_for_order, restore_for_cancel
from app.services.pricing import compute_breakdown, lock_coupon_for_redemption, money, validate_coupon
from app.services.refunds import refund_payment


def _hash_body(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode()).hexdigest()


def get_order_by_idempotency(db: Session, key: str) -> Order | None:
    return db.query(Order).filter(Order.idempotency_key == key).one_or_none()


def get_idempotency_record(db: Session, key: str) -> IdempotencyRecord | None:
    return db.query(IdempotencyRecord).filter(IdempotencyRecord.key == key).one_or_none()


def serialize_order(order: Order) -> dict[str, Any]:
    return {
        "id": str(order.id),
        "status": order.status,
        "subtotal": str(order.subtotal),
        "discount_amount": str(order.discount_amount),
        "delivery_fee": str(order.delivery_fee),
        "tax_amount": str(order.tax_amount),
        "total": str(order.total),
        "placed_at": order.placed_at.isoformat() if order.placed_at else None,
    }


def create_order(
    db: Session,
    *,
    user_id: uuid.UUID,
    role: str,
    address_id: uuid.UUID,
    payment_method: str,
    idempotency_key: str,
    coupon_code: str | None,
    delivery_instructions: str | None,
    store_id: uuid.UUID | None,
    settings: Settings | None = None,
    slot_start: datetime | None = None,
    slot_end: datetime | None = None,
    is_gift: bool = False,
    gift_recipient_name: str | None = None,
    gift_message: str | None = None,
    campaign_code: str | None = None,
    referral_code: str | None = None,
) -> Order:
    s = settings or get_settings()
    key = idempotency_key.strip()
    if not key:
        raise http_error(status.HTTP_400_BAD_REQUEST, "idempotency_required", "Idempotency-Key header is required")

    existing = get_order_by_idempotency(db, key)
    if existing is not None:
        if existing.user_id != user_id:
            raise http_error(status.HTTP_409_CONFLICT, "idempotency_conflict", "Idempotency key belongs to another user")
        return existing

    addr = (
        db.query(Address)
        .filter(Address.id == address_id, Address.user_id == user_id)
        .one_or_none()
    )
    if addr is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "address_not_found", "Address not found")
    if not addr.is_serviceable:
        raise http_error(status.HTTP_400_BAD_REQUEST, "address_not_serviceable", "Address is not serviceable")

    allowed_methods = (PaymentMethod.COD.value, PaymentMethod.SIMULATED_ONLINE.value, PaymentMethod.WALLET.value)
    if payment_method not in allowed_methods:
        raise http_error(status.HTTP_400_BAD_REQUEST, "invalid_payment_method", "Payment method must be cod, simulated_online, or wallet")

    cart = get_or_create_cart(db, user_id, None)
    quantities = {item.product_id: item.quantity for item in cart.items if item.quantity > 0}
    from app.services.fulfillment import choose_fulfillment_store

    chosen = choose_fulfillment_store(db, address=addr, quantities=quantities)
    if store_id is not None and store_id != chosen.id:
        record_audit(
            db,
            actor_user_id=user_id,
            action="order.store_hint_ignored",
            entity_type="store",
            entity_id=store_id,
            details={"chosen_store_id": str(chosen.id)},
        )
    if cart.store_id != chosen.id:
        cart.store_id = chosen.id
        db.flush()
    snapshot = build_cart_snapshot(db, cart, coupon_code=coupon_code)
    lines: list = []
    for line in snapshot.items:
        if line.out_of_stock:
            raise http_error(
                status.HTTP_400_BAD_REQUEST,
                "out_of_stock",
                f"{line.product_name} is out of stock",
                {"product_id": str(line.product_id)},
            )
        if line.quantity > line.available:
            raise http_error(
                status.HTTP_400_BAD_REQUEST,
                "insufficient_stock",
                f"Insufficient stock for {line.product_name}",
                {"product_id": str(line.product_id), "available": line.available},
            )
        if line.quantity <= 0:
            continue
        lines.append(line)

    if not lines:
        raise http_error(status.HTTP_400_BAD_REQUEST, "cart_empty", "Cart has no orderable items")

    subtotal = sum((ln.unit_price * ln.quantity for ln in lines), Decimal("0"))
    discount = Decimal("0")
    coupon_id: uuid.UUID | None = None
    if coupon_code:
        coupon, discount = validate_coupon(db, coupon_code, subtotal)
        if coupon is not None:
            coupon = lock_coupon_for_redemption(db, coupon)
            coupon_id = coupon.id
    from app.services.experience import membership_discount

    discount = min(money(discount + membership_discount(db, user_id, subtotal)), money(subtotal))
    campaign_row = None
    referral_row = None
    product_ids = [line.product_id for line in lines]
    if campaign_code:
        from app.services.promotions import campaign_discount

        campaign_row, extra = campaign_discount(
            db, code=campaign_code, user_id=user_id, subtotal=subtotal, product_ids=product_ids
        )
        discount = min(money(discount + extra), money(subtotal))
    if referral_code:
        from app.services.promotions import referral_discount

        referral_row, extra = referral_discount(db, code=referral_code, user_id=user_id, subtotal=subtotal)
        discount = min(money(discount + extra), money(subtotal))

    breakdown = compute_breakdown(subtotal, discount)

    if not breakdown.min_order_met:
        raise http_error(
            status.HTTP_400_BAD_REQUEST,
            "min_order_not_met",
            f"Minimum order amount is {s.min_order_amount} INR",
            {"min_order_amount": str(s.min_order_amount), "subtotal": str(subtotal)},
        )

    # Pre-lock inventory rows before writing the order.
    from app.services.inventory import get_inventory_for_update

    for line in lines:
        inv = get_inventory_for_update(db, store_id=cart.store_id, product_id=line.product_id)
        if inv is None or line.quantity > inv.quantity_on_hand:
            raise http_error(
                status.HTTP_400_BAD_REQUEST,
                "insufficient_stock",
                f"Insufficient stock for {line.product_name}",
            )

    if slot_start is not None and slot_end is not None:
        from app.services.experience import assert_slot_capacity

        assert_slot_capacity(db, store_id=cart.store_id, slot_start=slot_start, slot_end=slot_end)

    order_status = OrderStatus.PLACED.value
    pay_status = PaymentStatus.PENDING.value
    if payment_method in (PaymentMethod.SIMULATED_ONLINE.value, PaymentMethod.WALLET.value):
        pay_status = PaymentStatus.CAPTURED.value
        order_status = OrderStatus.CONFIRMED.value

    order = Order(
        user_id=user_id,
        store_id=cart.store_id,
        address_id=addr.id,
        status=order_status,
        subtotal=breakdown.subtotal,
        discount_amount=breakdown.discount_amount,
        delivery_fee=breakdown.delivery_fee,
        tax_amount=breakdown.tax_amount,
        total=breakdown.total,
        coupon_id=coupon_id,
        delivery_instructions=delivery_instructions,
        idempotency_key=key,
        placed_at=datetime.now(timezone.utc),
        slot_start=slot_start,
        slot_end=slot_end,
        is_gift=is_gift,
        gift_recipient_name=gift_recipient_name,
        gift_message=gift_message,
    )
    db.add(order)
    db.flush()
    order.order_number = f"QC{order.id.hex[:8].upper()}"

    if coupon_id is not None:
        db.add(
            CouponRedemption(
                coupon_id=coupon_id,
                user_id=user_id,
                order_id=order.id,
            )
        )
    if campaign_row is not None:
        from app.models import CampaignRedemption

        db.add(CampaignRedemption(campaign_id=campaign_row.id, user_id=user_id, order_id=order.id))
    if referral_row is not None:
        from app.models import ReferralRedemption

        db.add(ReferralRedemption(referral_id=referral_row.id, new_user_id=user_id, order_id=order.id))

    for line in lines:
        db.add(
            OrderItem(
                order_id=order.id,
                product_id=line.product_id,
                product_name=line.product_name,
                unit_label=line.unit_label,
                unit_price=line.unit_price,
                quantity=line.quantity,
                line_total=line.unit_price * line.quantity,
                status="pending",
                fulfilled_quantity=0,
            )
        )
        decrement_for_order(
            db,
            store_id=cart.store_id,
            product_id=line.product_id,
            quantity=line.quantity,
            order_id=order.id,
            actor_user_id=user_id,
        )

    if payment_method == PaymentMethod.WALLET.value:
        from app.services.experience import debit_wallet

        debit_wallet(db, user_id=user_id, amount=breakdown.total, entry_type="debit", order_id=order.id)

    db.add(
        Payment(
            order_id=order.id,
            method=payment_method,
            status=pay_status,
            amount=breakdown.total,
            provider="demo_pay" if payment_method != PaymentMethod.WALLET.value else "wallet",
            provider_ref=f"demo-{order.id.hex[:12]}" if payment_method != PaymentMethod.COD.value else None,
        )
    )

    clear_cart(db, cart)

    record_audit(
        db,
        actor_user_id=user_id,
        action="order.created",
        entity_type="order",
        entity_id=order.id,
        details={
            "total": str(breakdown.total),
            "payment_method": payment_method,
            "idempotency_key": key,
        },
    )

    body = serialize_order(order)
    db.add(
        IdempotencyRecord(
            key=key,
            request_hash=_hash_body(body),
            response_status=201,
            response_body=body,
        )
    )

    db.commit()
    db.refresh(order)
    return order


def cancel_order(
    db: Session,
    *,
    order_id: uuid.UUID,
    user_id: uuid.UUID,
    role: str,
) -> Order:
    order = (
        db.query(Order)
        .options(joinedload(Order.items))
        .filter(Order.id == order_id)
        .one_or_none()
    )
    if order is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "order_not_found", "Order not found")

    if role != UserRole.ADMIN.value and order.user_id != user_id:
        raise http_error(status.HTTP_403_FORBIDDEN, "forbidden", "Not allowed to cancel this order")

    assignment = (
        db.query(DeliveryAssignment)
        .filter(
            DeliveryAssignment.order_id == order.id,
            DeliveryAssignment.status.in_(ACTIVE_ASSIGNMENT_STATUSES),
        )
        .one_or_none()
    )
    assert_cancellable(order, assignment)

    for item in order.items:
        restore_for_cancel(
            db,
            store_id=order.store_id,
            product_id=item.product_id,
            quantity=item.quantity,
            order_id=order.id,
            actor_user_id=user_id,
        )

    order.status = OrderStatus.CANCELLED.value
    order.cancelled_at = datetime.now(timezone.utc)

    payment = db.query(Payment).filter(Payment.order_id == order.id).one_or_none()
    if payment is not None:
        if payment.status == PaymentStatus.CAPTURED.value:
            remaining = payment.amount - (payment.refunded_amount or 0)
            if remaining > 0:
                refund_payment(
                    db,
                    payment=payment,
                    amount=remaining,
                    reason="cancellation",
                    actor_user_id=user_id,
                )
        elif payment.status != PaymentStatus.REFUNDED.value:
            payment.status = PaymentStatus.FAILED.value

    record_audit(
        db,
        actor_user_id=user_id,
        action="order.cancelled",
        entity_type="order",
        entity_id=order.id,
        details={},
    )

    db.commit()
    db.refresh(order)
    return order


def reorder_into_cart(
    db: Session, *, order_id: uuid.UUID, user_id: uuid.UUID, role: str
) -> tuple[int, list[str]]:
    order = (
        db.query(Order)
        .options(joinedload(Order.items))
        .filter(Order.id == order_id)
        .one_or_none()
    )
    if order is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "order_not_found", "Order not found")
    if role != UserRole.ADMIN.value and order.user_id != user_id:
        raise http_error(status.HTTP_403_FORBIDDEN, "forbidden", "Not allowed to access this order")

    cart = get_or_create_cart(db, user_id, order.store_id)
    skipped: list[str] = []
    added = 0
    for item in order.items:
        product = db.query(Product).filter(Product.id == item.product_id, Product.is_active.is_(True)).one_or_none()
        if product is None:
            skipped.append(item.product_name)
            continue
        from app.services.cart import upsert_cart_item

        upsert_cart_item(db, cart, item.product_id, item.quantity)
        added += 1

    db.commit()
    return added, skipped