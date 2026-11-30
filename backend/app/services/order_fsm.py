"""Order status finite-state machine — validated transitions."""

from __future__ import annotations

import uuid
from typing import Final

from fastapi import status
from sqlalchemy.orm import Session

from app.errors import http_error
from app.models import DeliveryAssignment, Order
from app.models.enums import DeliveryAssignmentStatus, OrderStatus, UserRole
from app.services.audit import record_audit

# Linear fulfilment path after checkout.
LIFECYCLE_FORWARD: Final[frozenset[tuple[str, str]]] = frozenset(
    {
        (OrderStatus.PLACED.value, OrderStatus.CONFIRMED.value),
        (OrderStatus.CONFIRMED.value, OrderStatus.PICKING.value),
        (OrderStatus.PICKING.value, OrderStatus.PACKED.value),
        (OrderStatus.PACKED.value, OrderStatus.ASSIGNED.value),
        (OrderStatus.ASSIGNED.value, OrderStatus.PICKED_UP.value),
        (OrderStatus.PICKED_UP.value, OrderStatus.OUT_FOR_DELIVERY.value),
        (OrderStatus.OUT_FOR_DELIVERY.value, OrderStatus.DELIVERED.value),
    }
)

# Admin may only advance store-side prep (not rider leg).
ADMIN_ADVANCE: Final[dict[str, frozenset[str]]] = {
    OrderStatus.PLACED.value: frozenset({OrderStatus.CONFIRMED.value}),
    OrderStatus.CONFIRMED.value: frozenset({OrderStatus.PICKING.value}),
    OrderStatus.PICKING.value: frozenset({OrderStatus.PACKED.value}),
}

# Customer/admin cancel while ops have not handed off to a rider.
CANCELLABLE_STATUSES: Final[frozenset[str]] = frozenset(
    {
        OrderStatus.PLACED.value,
        OrderStatus.CONFIRMED.value,
        OrderStatus.PICKING.value,
        OrderStatus.PACKED.value,
    }
)

ACTIVE_ASSIGNMENT_STATUSES: Final[frozenset[str]] = frozenset(
    {
        DeliveryAssignmentStatus.OFFERED.value,
        DeliveryAssignmentStatus.ACCEPTED.value,
        DeliveryAssignmentStatus.IN_PROGRESS.value,
    }
)


def is_valid_transition(current: str, target: str) -> bool:
    return (current, target) in LIFECYCLE_FORWARD


def advance_order_status(
    db: Session,
    *,
    order_id: uuid.UUID,
    new_status: str,
    actor_user_id: uuid.UUID,
    actor_role: str,
) -> Order:
    """Prep transitions. Admin covers the whole prep path. A picker may only pick and pack."""
    if actor_role == UserRole.PICKER.value:
        if new_status not in (OrderStatus.PICKING.value, OrderStatus.PACKED.value):
            raise http_error(status.HTTP_403_FORBIDDEN, "forbidden", "Picker cannot set that status")
    elif actor_role != UserRole.ADMIN.value:
        raise http_error(status.HTTP_403_FORBIDDEN, "forbidden", "Only admin may advance order prep status")

    order = db.query(Order).filter(Order.id == order_id).one_or_none()
    if order is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "order_not_found", "Order not found")

    allowed = ADMIN_ADVANCE.get(order.status, frozenset())
    if new_status not in allowed:
        raise http_error(
            status.HTTP_400_BAD_REQUEST,
            "invalid_status_transition",
            f"Cannot transition order from {order.status} to {new_status}",
            {"current": order.status, "requested": new_status, "allowed": list(allowed)},
        )

    previous = order.status
    order.status = new_status
    record_audit(
        db,
        actor_user_id=actor_user_id,
        action="order.status_advanced",
        entity_type="order",
        entity_id=order.id,
        details={"from": previous, "to": new_status},
    )
    db.commit()
    db.refresh(order)
    return order


def assert_cancellable(order: Order, assignment: DeliveryAssignment | None) -> None:
    if order.status not in CANCELLABLE_STATUSES:
        raise http_error(
            status.HTTP_400_BAD_REQUEST,
            "order_not_cancellable",
            "Order cannot be cancelled in its current status",
            {"status": order.status},
        )
    if order.status == OrderStatus.PACKED.value and assignment is not None:
        if assignment.status in ACTIVE_ASSIGNMENT_STATUSES:
            raise http_error(
                status.HTTP_400_BAD_REQUEST,
                "order_not_cancellable",
                "Cannot cancel packed order with an active delivery assignment",
                {"assignment_status": assignment.status},
            )