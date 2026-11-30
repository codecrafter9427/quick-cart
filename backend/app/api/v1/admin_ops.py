"""Admin order lifecycle and delivery assignment."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session, joinedload

from app.dependencies import AuthContext, require_role
from app.db.session import get_db
from app.models import DeliveryAssignment, Order, User
from app.models.enums import UserRole
from app.schemas.delivery import (
    AdminDeliveryListResponse,
    AdminDeliveryRow,
    AssignPartnerBody,
    OrderStatusBody,
    PartnerListItem,
    PartnerListResponse,
)
from app.schemas.order import OrderItemOut, OrderOut, PaymentOut
from app.services.delivery import assign_partner, list_partners_admin
from app.services.order_fsm import advance_order_status
from app.services.orders import cancel_order

router = APIRouter(prefix="/admin", tags=["admin-ops"])


def _order_out(db: Session, order: Order) -> OrderOut:
    payment = order.payment
    user = db.query(User).filter(User.id == order.user_id).one_or_none()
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
        customer_name=user.display_name if user else None,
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


@router.post("/orders/{order_id}/status", response_model=OrderOut)
def admin_advance_order_status(
    order_id: uuid.UUID,
    body: OrderStatusBody,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_role(UserRole.ADMIN.value)),
) -> OrderOut:
    order = advance_order_status(
        db,
        order_id=order_id,
        new_status=body.status,
        actor_user_id=auth.user_id,
        actor_role=auth.role,
    )
    order = (
        db.query(Order)
        .options(joinedload(Order.items), joinedload(Order.payment))
        .filter(Order.id == order.id)
        .one()
    )
    return _order_out(db, order)


@router.post("/orders/{order_id}/assign")
def admin_assign_partner(
    order_id: uuid.UUID,
    body: AssignPartnerBody,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_role(UserRole.ADMIN.value)),
) -> dict:
    assignment = assign_partner(
        db,
        order_id=order_id,
        partner_id=body.partner_id,
        actor_user_id=auth.user_id,
    )
    return {
        "assignment_id": str(assignment.id),
        "order_id": str(assignment.order_id),
        "partner_id": str(assignment.partner_id),
        "status": assignment.status,
    }


@router.post("/orders/{order_id}/cancel", response_model=OrderOut)
def admin_cancel_order(
    order_id: uuid.UUID,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_role(UserRole.ADMIN.value)),
) -> OrderOut:
    order = cancel_order(db, order_id=order_id, user_id=auth.user_id, role=auth.role)
    order = (
        db.query(Order)
        .options(joinedload(Order.items), joinedload(Order.payment))
        .filter(Order.id == order.id)
        .one()
    )
    return _order_out(db, order)


@router.get("/delivery-partners", response_model=PartnerListResponse)
def admin_list_partners(
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_role(UserRole.ADMIN.value)),
) -> PartnerListResponse:
    rows = list_partners_admin(db)
    return PartnerListResponse(items=[PartnerListItem(**r) for r in rows])


@router.get("/deliveries", response_model=AdminDeliveryListResponse)
def admin_list_deliveries(
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_role(UserRole.ADMIN.value)),
    status_filter: str | None = Query(None, alias="status"),
    partner_id: uuid.UUID | None = Query(None),
) -> AdminDeliveryListResponse:
    query = db.query(DeliveryAssignment)
    if status_filter:
        query = query.filter(DeliveryAssignment.status == status_filter)
    if partner_id:
        query = query.filter(DeliveryAssignment.partner_id == partner_id)
    rows = query.order_by(DeliveryAssignment.offered_at.desc()).limit(100).all()
    return AdminDeliveryListResponse(
        items=[
            AdminDeliveryRow(
                id=r.id,
                status=r.status,
                order_id=r.order_id,
                partner_id=r.partner_id,
                offered_at=r.offered_at,
                accepted_at=r.accepted_at,
                completed_at=r.completed_at,
            )
            for r in rows
        ]
    )