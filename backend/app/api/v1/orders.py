"""Checkout and order lifecycle."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, status
from sqlalchemy.orm import Session, joinedload

from app.dependencies import AuthContext, get_auth_context, require_role
from app.errors import http_error
from app.db.session import get_db
from app.models import Order, Payment, User
from app.models.enums import UserRole
from app.schemas.order import (
    OrderCreateBody,
    OrderItemOut,
    OrderListResponse,
    OrderOut,
    PaymentOut,
    ReorderOut,
)
from app.schemas.delivery import OrderTrackingOut, TrackingEventOut
from app.services.delivery import get_order_tracking
from app.services.orders import cancel_order, create_order, reorder_into_cart

router = APIRouter(prefix="/orders", tags=["orders"])


def _customer_names(db: Session, user_ids: set[uuid.UUID]) -> dict[uuid.UUID, str]:
    if not user_ids:
        return {}
    rows = db.query(User).filter(User.id.in_(user_ids)).all()
    return {row.id: row.display_name for row in rows}


def _with_names(db: Session, orders: list[Order]) -> list[OrderOut]:
    names = _customer_names(db, {order.user_id for order in orders})
    return [_order_out(order, customer_name=names.get(order.user_id)) for order in orders]


def _order_out(order: Order, *, customer_name: str | None = None) -> OrderOut:
    payment = order.payment
    return OrderOut(
        id=order.id,
        user_id=order.user_id,
        store_id=order.store_id,
        address_id=order.address_id,
        status=order.status,
        subtotal=order.subtotal,
        discount_amount=order.discount_amount,
        delivery_fee=order.delivery_fee,
        tax_amount=order.tax_amount,
        total=order.total,
        delivery_instructions=order.delivery_instructions,
        idempotency_key=order.idempotency_key,
        placed_at=order.placed_at,
        cancelled_at=order.cancelled_at,
        customer_name=customer_name,
        items=[
            OrderItemOut(
                product_id=i.product_id,
                product_name=i.product_name,
                unit_label=i.unit_label,
                unit_price=i.unit_price,
                quantity=i.quantity,
                line_total=i.line_total,
            )
            for i in order.items
        ],
        payment=(
            PaymentOut(
                method=payment.method,
                status=payment.status,
                amount=payment.amount,
                provider=payment.provider,
                provider_ref=payment.provider_ref,
            )
            if payment
            else None
        ),
    )


@router.post("", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
def place_order(
    body: OrderCreateBody,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_role(UserRole.CUSTOMER.value)),
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> OrderOut:
    if not idempotency_key or not idempotency_key.strip():
        raise http_error(
            status.HTTP_400_BAD_REQUEST,
            "idempotency_required",
            "Idempotency-Key header is required",
        )

    existing = db.query(Order).filter(Order.idempotency_key == idempotency_key.strip()).one_or_none()
    if existing is not None:
        if existing.user_id != auth.user_id:
            raise http_error(status.HTTP_409_CONFLICT, "idempotency_conflict", "Idempotency key in use")
        db.refresh(existing)
        existing = (
            db.query(Order)
            .options(joinedload(Order.items), joinedload(Order.payment))
            .filter(Order.id == existing.id)
            .one()
        )
        return _with_names(db, [existing])[0]

    order = create_order(
        db,
        user_id=auth.user_id,
        role=auth.role,
        address_id=body.address_id,
        payment_method=body.payment_method,
        idempotency_key=idempotency_key,
        coupon_code=body.coupon_code,
        delivery_instructions=body.delivery_instructions,
        store_id=body.store_id,
    )
    order = (
        db.query(Order)
        .options(joinedload(Order.items), joinedload(Order.payment))
        .filter(Order.id == order.id)
        .one()
    )
    return _with_names(db, [order])[0]


@router.get("", response_model=OrderListResponse)
def list_orders(
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(get_auth_context),
    status_filter: str | None = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
) -> OrderListResponse:
    query = db.query(Order)
    if auth.role != UserRole.ADMIN.value:
        query = query.filter(Order.user_id == auth.user_id)
    if status_filter:
        query = query.filter(Order.status == status_filter)

    total = query.count()
    rows = (
        query.options(joinedload(Order.items), joinedload(Order.payment))
        .order_by(Order.placed_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return OrderListResponse(
        items=_with_names(db, rows),
        page=page,
        page_size=page_size,
        total=total,
    )


@router.get("/{order_id}", response_model=OrderOut)
def get_order(
    order_id: uuid.UUID,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(get_auth_context),
) -> OrderOut:
    order = (
        db.query(Order)
        .options(joinedload(Order.items), joinedload(Order.payment))
        .filter(Order.id == order_id)
        .one_or_none()
    )
    if order is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "order_not_found", "Order not found")
    if auth.role != UserRole.ADMIN.value and order.user_id != auth.user_id:
        raise http_error(status.HTTP_403_FORBIDDEN, "forbidden", "Not allowed to view this order")
    return _with_names(db, [order])[0]


@router.post("/{order_id}/cancel", response_model=OrderOut)
def cancel_order_endpoint(
    order_id: uuid.UUID,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(get_auth_context),
) -> OrderOut:
    order = cancel_order(db, order_id=order_id, user_id=auth.user_id, role=auth.role)
    order = (
        db.query(Order)
        .options(joinedload(Order.items), joinedload(Order.payment))
        .filter(Order.id == order.id)
        .one()
    )
    return _with_names(db, [order])[0]


@router.get("/{order_id}/tracking", response_model=OrderTrackingOut)
def order_tracking(
    order_id: uuid.UUID,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(get_auth_context),
) -> OrderTrackingOut:
    order = db.query(Order).filter(Order.id == order_id).one_or_none()
    if order is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "order_not_found", "Order not found")
    if auth.role != UserRole.ADMIN.value and order.user_id != auth.user_id:
        raise http_error(status.HTTP_403_FORBIDDEN, "forbidden", "Not allowed to view this order")

    data = get_order_tracking(db, order_id)
    return OrderTrackingOut(
        order_id=data["order_id"],
        order_status=data["order_status"],
        assignment_id=data["assignment_id"],
        is_simulated=data["is_simulated"],
        events=[
            TrackingEventOut(
                id=e.id,
                status=e.status,
                lat=e.lat,
                lng=e.lng,
                note=e.note,
                is_simulated=e.is_simulated,
                created_at=e.created_at,
            )
            for e in data["events"]
        ],
    )


@router.post("/{order_id}/reorder", response_model=ReorderOut)
def reorder_endpoint(
    order_id: uuid.UUID,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(get_auth_context),
) -> ReorderOut:
    added, skipped = reorder_into_cart(db, order_id=order_id, user_id=auth.user_id, role=auth.role)
    return ReorderOut(added=added, skipped=skipped)