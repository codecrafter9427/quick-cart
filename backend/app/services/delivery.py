"""Delivery assignment, partner flows, simulated tracking."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from fastapi import status
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.errors import http_error
from app.models import (
    Address,
    DeliveryAssignment,
    DeliveryPartner,
    DeliveryTrackingEvent,
    Order,
    OrderItem,
    Payment,
    Store,
    User,
)
from app.models.enums import (
    DeliveryAssignmentStatus,
    OrderStatus,
    PaymentMethod,
    PaymentStatus,
    UserRole,
)
from app.services.audit import record_audit
from app.services.order_fsm import ACTIVE_ASSIGNMENT_STATUSES, is_valid_transition
from app.services.serviceability import _haversine_km

# Demo partner payout: flat ₹30 per completed delivery (not a real payout integration).
PARTNER_FEE_PER_DELIVERY = Decimal("30.00")
MAX_OPEN_ASSIGNMENTS = 3
TRAVEL_MINUTES_PER_KM = 3
FAILURE_REASONS = frozenset({"partner_unavailable", "customer_unreachable", "damaged"})


def get_partner_for_user(db: Session, user_id: uuid.UUID) -> DeliveryPartner:
    partner = db.query(DeliveryPartner).filter(DeliveryPartner.user_id == user_id).one_or_none()
    if partner is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "partner_not_found", "Delivery partner profile not found")
    return partner


def simulated_coords(address: Address | None) -> tuple[Decimal, Decimal]:
    if address is not None and address.lat is not None and address.lng is not None:
        base_lat, base_lng = address.lat, address.lng
    else:
        base_lat = Decimal("12.9351920")
        base_lng = Decimal("77.6244800")
    return (base_lat + Decimal("0.0015000"), base_lng + Decimal("0.0020000"))


def _get_order(db: Session, order_id: uuid.UUID) -> Order:
    order = (
        db.query(Order)
        .options(joinedload(Order.items), joinedload(Order.payment))
        .filter(Order.id == order_id)
        .one_or_none()
    )
    if order is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "order_not_found", "Order not found")
    return order


def _get_assignment_for_order(db: Session, order_id: uuid.UUID) -> DeliveryAssignment | None:
    """Active assignment if one exists, otherwise the latest offer including rejections."""
    rows = (
        db.query(DeliveryAssignment)
        .filter(DeliveryAssignment.order_id == order_id)
        .order_by(DeliveryAssignment.offered_at.desc())
        .all()
    )
    for row in rows:
        if row.status in ACTIVE_ASSIGNMENT_STATUSES:
            return row
    return rows[0] if rows else None


def _get_active_assignment(db: Session, order_id: uuid.UUID) -> DeliveryAssignment | None:
    return (
        db.query(DeliveryAssignment)
        .filter(
            DeliveryAssignment.order_id == order_id,
            DeliveryAssignment.status.in_(ACTIVE_ASSIGNMENT_STATUSES),
        )
        .one_or_none()
    )


def _add_tracking_event(
    db: Session,
    *,
    assignment_id: uuid.UUID,
    status_value: str,
    lat: Decimal | None,
    lng: Decimal | None,
    note: str | None,
    is_simulated: bool = True,
) -> DeliveryTrackingEvent:
    ev = DeliveryTrackingEvent(
        assignment_id=assignment_id,
        status=status_value,
        lat=lat,
        lng=lng,
        note=note,
        is_simulated=is_simulated,
    )
    db.add(ev)
    return ev


def _open_assignment_count(db: Session, partner_id: uuid.UUID) -> int:
    return (
        db.query(DeliveryAssignment)
        .filter(
            DeliveryAssignment.partner_id == partner_id,
            DeliveryAssignment.status.in_(ACTIVE_ASSIGNMENT_STATUSES),
        )
        .count()
    )


def _estimate_eta(db: Session, order: Order) -> tuple[int, Decimal | None]:
    """Prep minutes plus a straight-line travel estimate. This is not live traffic."""
    store = db.query(Store).filter(Store.id == order.store_id).one_or_none()
    address = db.query(Address).filter(Address.id == order.address_id).one_or_none()
    prep = store.delivery_eta_minutes if store is not None else 15
    if (
        store is None
        or address is None
        or address.lat is None
        or address.lng is None
    ):
        return prep, None
    km = _haversine_km(store.lat, store.lng, address.lat, address.lng)
    travel = int(round(km * TRAVEL_MINUTES_PER_KM))
    return prep + travel, Decimal(str(round(km, 2)))


def assign_partner(
    db: Session,
    *,
    order_id: uuid.UUID,
    partner_id: uuid.UUID,
    actor_user_id: uuid.UUID,
) -> DeliveryAssignment:
    order = _get_order(db, order_id)
    if order.status not in (OrderStatus.PACKED.value, OrderStatus.CONFIRMED.value):
        raise http_error(
            status.HTTP_400_BAD_REQUEST,
            "order_not_assignable",
            "Order must be packed or confirmed before assigning a partner",
            {"status": order.status},
        )

    existing = _get_active_assignment(db, order_id)
    if existing is not None:
        raise http_error(
            status.HTTP_409_CONFLICT,
            "assignment_exists",
            "Order already has a delivery assignment",
            {"assignment_id": str(existing.id)},
        )

    partner = db.query(DeliveryPartner).filter(DeliveryPartner.id == partner_id).one_or_none()
    if partner is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "partner_not_found", "Delivery partner not found")
    if not partner.is_available:
        raise http_error(
            status.HTTP_400_BAD_REQUEST,
            "partner_unavailable",
            "Delivery partner is not available",
            {"partner_id": str(partner_id)},
        )

    now = datetime.now(timezone.utc)
    eta_minutes, eta_distance = _estimate_eta(db, order)
    assignment = DeliveryAssignment(
        order_id=order.id,
        partner_id=partner.id,
        status=DeliveryAssignmentStatus.OFFERED.value,
        offered_at=now,
        accepted_at=None,
        completed_at=None,
        eta_minutes=eta_minutes,
        eta_distance_km=eta_distance,
    )
    db.add(assignment)
    order.status = OrderStatus.ASSIGNED.value

    record_audit(
        db,
        actor_user_id=actor_user_id,
        action="delivery.assigned",
        entity_type="delivery_assignment",
        entity_id=assignment.id,
        details={"order_id": str(order.id), "partner_id": str(partner.id)},
    )
    db.commit()
    db.refresh(assignment)
    return assignment


def auto_assign_partner(db: Session, *, order_id: uuid.UUID, actor_user_id: uuid.UUID) -> DeliveryAssignment:
    """Offer the packed order to the available partner with the fewest open assignments."""
    partners = (
        db.query(DeliveryPartner)
        .filter(DeliveryPartner.is_available.is_(True))
        .order_by(DeliveryPartner.id)
        .all()
    )
    ranked = sorted(
        ((partner, _open_assignment_count(db, partner.id)) for partner in partners),
        key=lambda row: (row[1], str(row[0].id)),
    )
    for partner, open_count in ranked:
        if open_count >= MAX_OPEN_ASSIGNMENTS:
            continue
        return assign_partner(
            db,
            order_id=order_id,
            partner_id=partner.id,
            actor_user_id=actor_user_id,
        )
    raise http_error(
        status.HTTP_400_BAD_REQUEST,
        "no_available_partner",
        "No available partner is under the open-assignment limit",
    )


def fail_assignment(
    db: Session,
    *,
    assignment_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    reason: str,
    partner_user_id: uuid.UUID | None = None,
) -> DeliveryAssignment:
    if reason not in FAILURE_REASONS:
        raise http_error(
            status.HTTP_400_BAD_REQUEST,
            "invalid_failure_reason",
            "Reason must be partner_unavailable, customer_unreachable, or damaged",
        )
    assignment = db.query(DeliveryAssignment).filter(DeliveryAssignment.id == assignment_id).one_or_none()
    if assignment is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "assignment_not_found", "Assignment not found")
    if partner_user_id is not None:
        partner = get_partner_for_user(db, partner_user_id)
        if assignment.partner_id != partner.id:
            raise http_error(status.HTTP_403_FORBIDDEN, "forbidden", "Not your assignment")
    if assignment.status == DeliveryAssignmentStatus.FAILED.value:
        return assignment
    if assignment.status not in ACTIVE_ASSIGNMENT_STATUSES:
        raise http_error(
            status.HTTP_400_BAD_REQUEST,
            "invalid_assignment_state",
            "Only an open assignment can be marked failed",
            {"status": assignment.status},
        )
    order = _get_order(db, assignment.order_id)
    if order.status == OrderStatus.DELIVERED.value:
        raise http_error(status.HTTP_400_BAD_REQUEST, "already_delivered", "A delivered order cannot be failed")
    assignment.status = DeliveryAssignmentStatus.FAILED.value
    assignment.failure_reason = reason
    if order.status in (
        OrderStatus.ASSIGNED.value,
        OrderStatus.PICKED_UP.value,
        OrderStatus.OUT_FOR_DELIVERY.value,
    ):
        order.status = OrderStatus.PACKED.value
    record_audit(
        db,
        actor_user_id=actor_user_id,
        action="delivery.failed",
        entity_type="delivery_assignment",
        entity_id=assignment.id,
        details={"order_id": str(order.id), "reason": reason},
    )
    db.commit()
    db.refresh(assignment)
    return assignment


def batch_assign(
    db: Session,
    *,
    partner_id: uuid.UUID,
    order_ids: list[uuid.UUID],
    actor_user_id: uuid.UUID,
) -> list[DeliveryAssignment]:
    """Assign several packed orders to one partner in nearest-neighbor sequence."""
    if len(order_ids) < 2:
        raise http_error(status.HTTP_400_BAD_REQUEST, "batch_too_small", "A batch needs at least two orders")
    partner = db.query(DeliveryPartner).filter(DeliveryPartner.id == partner_id).one_or_none()
    if partner is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "partner_not_found", "Delivery partner not found")
    if not partner.is_available:
        raise http_error(status.HTTP_400_BAD_REQUEST, "partner_unavailable", "Delivery partner is not available")
    orders = [_get_order(db, order_id) for order_id in order_ids]
    for order in orders:
        if order.status != OrderStatus.PACKED.value:
            raise http_error(
                status.HTTP_400_BAD_REQUEST,
                "order_not_assignable",
                "Every batched order must be packed",
                {"order_id": str(order.id), "status": order.status},
            )
        if _get_active_assignment(db, order.id) is not None:
            raise http_error(status.HTTP_409_CONFLICT, "assignment_exists", "Order already has a delivery assignment")
    open_count = _open_assignment_count(db, partner.id)
    if open_count + len(orders) > MAX_OPEN_ASSIGNMENTS:
        raise http_error(
            status.HTTP_400_BAD_REQUEST,
            "partner_at_capacity",
            "Partner would exceed the open-assignment limit",
        )
    sequenced = _nearest_neighbor(db, orders)
    batch_id = uuid.uuid4()
    created: list[DeliveryAssignment] = []
    for index, order in enumerate(sequenced, start=1):
        assignment = assign_partner(
            db,
            order_id=order.id,
            partner_id=partner.id,
            actor_user_id=actor_user_id,
        )
        assignment.batch_id = batch_id
        assignment.route_sequence = index
        db.commit()
        db.refresh(assignment)
        created.append(assignment)
    return created


def _nearest_neighbor(db: Session, orders: list[Order]) -> list[Order]:
    store = db.query(Store).filter(Store.id == orders[0].store_id).one()
    addresses = {
        row.id: row
        for row in db.query(Address).filter(Address.id.in_([order.address_id for order in orders])).all()
    }
    remaining = list(orders)
    current_lat, current_lng = store.lat, store.lng
    ordered: list[Order] = []
    while remaining:
        def distance(order: Order) -> float:
            address = addresses.get(order.address_id)
            if address is None or address.lat is None or address.lng is None:
                return 1e9
            return _haversine_km(current_lat, current_lng, address.lat, address.lng)

        nxt = min(remaining, key=distance)
        ordered.append(nxt)
        remaining.remove(nxt)
        address = addresses.get(nxt.address_id)
        if address is not None and address.lat is not None and address.lng is not None:
            current_lat, current_lng = address.lat, address.lng
    return ordered


def accept_assignment(db: Session, *, assignment_id: uuid.UUID, partner_user_id: uuid.UUID) -> DeliveryAssignment:
    partner = get_partner_for_user(db, partner_user_id)
    assignment = db.query(DeliveryAssignment).filter(DeliveryAssignment.id == assignment_id).one_or_none()
    if assignment is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "assignment_not_found", "Assignment not found")
    if assignment.partner_id != partner.id:
        raise http_error(status.HTTP_403_FORBIDDEN, "forbidden", "Not your assignment")

    if assignment.status != DeliveryAssignmentStatus.OFFERED.value:
        raise http_error(
            status.HTTP_400_BAD_REQUEST,
            "invalid_assignment_state",
            "Assignment is not in offered state",
            {"status": assignment.status},
        )

    assignment.status = DeliveryAssignmentStatus.ACCEPTED.value
    assignment.accepted_at = datetime.now(timezone.utc)
    record_audit(
        db,
        actor_user_id=partner_user_id,
        action="delivery.accepted",
        entity_type="delivery_assignment",
        entity_id=assignment.id,
        details={},
    )
    db.commit()
    db.refresh(assignment)
    return assignment


def reject_assignment(db: Session, *, assignment_id: uuid.UUID, partner_user_id: uuid.UUID) -> Order:
    partner = get_partner_for_user(db, partner_user_id)
    assignment = db.query(DeliveryAssignment).filter(DeliveryAssignment.id == assignment_id).one_or_none()
    if assignment is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "assignment_not_found", "Assignment not found")
    if assignment.partner_id != partner.id:
        raise http_error(status.HTTP_403_FORBIDDEN, "forbidden", "Not your assignment")

    if assignment.status != DeliveryAssignmentStatus.OFFERED.value:
        raise http_error(
            status.HTTP_400_BAD_REQUEST,
            "invalid_assignment_state",
            "Only offered assignments can be rejected",
            {"status": assignment.status},
        )

    order = _get_order(db, assignment.order_id)
    assignment.status = DeliveryAssignmentStatus.REJECTED.value
    order.status = OrderStatus.PACKED.value

    record_audit(
        db,
        actor_user_id=partner_user_id,
        action="delivery.rejected",
        entity_type="delivery_assignment",
        entity_id=assignment.id,
        details={"order_id": str(order.id)},
    )
    db.commit()
    db.refresh(order)
    return order


def partner_update_delivery_status(
    db: Session,
    *,
    assignment_id: uuid.UUID,
    partner_user_id: uuid.UUID,
    status_value: str,
    lat: Decimal | None,
    lng: Decimal | None,
    note: str | None,
    proof_photo_url: str | None = None,
) -> DeliveryAssignment:
    partner = get_partner_for_user(db, partner_user_id)
    assignment = (
        db.query(DeliveryAssignment)
        .filter(DeliveryAssignment.id == assignment_id)
        .one_or_none()
    )
    if assignment is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "assignment_not_found", "Assignment not found")
    if assignment.partner_id != partner.id:
        raise http_error(status.HTTP_403_FORBIDDEN, "forbidden", "Not your assignment")

    order = _get_order(db, assignment.order_id)
    address = db.query(Address).filter(Address.id == order.address_id).one_or_none()

    allowed_partner_status = {
        OrderStatus.PICKED_UP.value,
        OrderStatus.OUT_FOR_DELIVERY.value,
        OrderStatus.DELIVERED.value,
    }
    if status_value not in allowed_partner_status:
        raise http_error(
            status.HTTP_400_BAD_REQUEST,
            "invalid_status",
            "Partner may only report picked_up, out_for_delivery, or delivered",
        )

    if assignment.status not in (
        DeliveryAssignmentStatus.ACCEPTED.value,
        DeliveryAssignmentStatus.IN_PROGRESS.value,
    ):
        raise http_error(
            status.HTTP_400_BAD_REQUEST,
            "invalid_assignment_state",
            "Assignment must be accepted or in progress",
            {"status": assignment.status},
        )

    if not is_valid_transition(order.status, status_value):
        raise http_error(
            status.HTTP_400_BAD_REQUEST,
            "invalid_status_transition",
            f"Cannot move order from {order.status} to {status_value}",
            {"current": order.status, "requested": status_value},
        )

    device_fix = lat is not None and lng is not None
    sim_lat, sim_lng = simulated_coords(address)
    event_lat = lat if lat is not None else sim_lat
    event_lng = lng if lng is not None else sim_lng

    order.status = status_value

    if status_value == OrderStatus.PICKED_UP.value:
        assignment.status = DeliveryAssignmentStatus.IN_PROGRESS.value
    elif status_value == OrderStatus.DELIVERED.value:
        assignment.status = DeliveryAssignmentStatus.COMPLETED.value
        assignment.completed_at = datetime.now(timezone.utc)
        partner.total_deliveries += 1
        payment = order.payment
        if payment is not None and payment.method == PaymentMethod.COD.value:
            if payment.status == PaymentStatus.PENDING.value:
                payment.status = PaymentStatus.CAPTURED.value
                payment.provider_ref = payment.provider_ref or f"cod-{order.id.hex[:12]}"
        from app.services.experience import earn_loyalty

        earn_loyalty(db, order)
        if note:
            assignment.proof_note = note
        if proof_photo_url:
            assignment.proof_photo_url = proof_photo_url

    _add_tracking_event(
        db,
        assignment_id=assignment.id,
        status_value=status_value,
        lat=event_lat,
        lng=event_lng,
        note=note or "Simulated GPS ping",
        is_simulated=not device_fix,
    )

    record_audit(
        db,
        actor_user_id=partner_user_id,
        action="delivery.status_updated",
        entity_type="delivery_assignment",
        entity_id=assignment.id,
        details={"order_status": status_value},
    )
    db.commit()
    db.refresh(assignment)
    return assignment


def list_partners_admin(db: Session) -> list[dict[str, Any]]:
    partners = db.query(DeliveryPartner).options(joinedload(DeliveryPartner.user)).all()
    active_statuses = (
        DeliveryAssignmentStatus.OFFERED.value,
        DeliveryAssignmentStatus.ACCEPTED.value,
        DeliveryAssignmentStatus.IN_PROGRESS.value,
    )
    counts = dict(
        db.query(DeliveryAssignment.partner_id, func.count())
        .filter(DeliveryAssignment.status.in_(active_statuses))
        .group_by(DeliveryAssignment.partner_id)
        .all()
    )
    out: list[dict[str, Any]] = []
    for p in partners:
        user = p.user
        out.append(
            {
                "id": p.id,
                "user_id": p.user_id,
                "display_name": user.display_name if user else "",
                "email": user.email if user else "",
                "vehicle_type": p.vehicle_type,
                "is_available": p.is_available,
                "rating": p.rating,
                "total_deliveries": p.total_deliveries,
                "active_assignments": counts.get(p.id, 0),
            }
        )
    return out


def partner_earnings(db: Session, partner_id: uuid.UUID) -> dict[str, Any]:
    completed = (
        db.query(DeliveryAssignment)
        .filter(
            DeliveryAssignment.partner_id == partner_id,
            DeliveryAssignment.status == DeliveryAssignmentStatus.COMPLETED.value,
        )
        .count()
    )
    total = PARTNER_FEE_PER_DELIVERY * completed
    return {
        "completed_deliveries": completed,
        "fee_per_delivery_inr": str(PARTNER_FEE_PER_DELIVERY),
        "total_earnings_inr": str(total),
        "note": "Demo flat fee per delivery; not a real payout integration.",
    }


def get_order_tracking(
    db: Session,
    order_id: uuid.UUID,
) -> dict[str, Any]:
    order = _get_order(db, order_id)
    assignment = _get_assignment_for_order(db, order_id)
    events: list[DeliveryTrackingEvent] = []
    if assignment is not None:
        events = (
            db.query(DeliveryTrackingEvent)
            .filter(DeliveryTrackingEvent.assignment_id == assignment.id)
            .order_by(DeliveryTrackingEvent.created_at.asc())
            .all()
        )
    return {
        "order_id": order.id,
        "order_status": order.status,
        "assignment_id": assignment.id if assignment else None,
        "is_simulated": True,
        "events": events,
    }


def assignment_detail_payload(
    db: Session,
    assignment: DeliveryAssignment,
) -> dict[str, Any]:
    order = (
        db.query(Order)
        .options(joinedload(Order.items))
        .filter(Order.id == assignment.order_id)
        .one()
    )
    address = db.query(Address).filter(Address.id == order.address_id).one()
    items = [
        {
            "product_name": i.product_name,
            "quantity": i.quantity,
            "unit_label": i.unit_label,
        }
        for i in order.items
    ]
    lat = address.lat
    lng = address.lng
    maps_url = None
    if lat is not None and lng is not None:
        maps_url = f"geo:{lat},{lng}?q={lat},{lng}"

    return {
        "id": assignment.id,
        "status": assignment.status,
        "offered_at": assignment.offered_at,
        "accepted_at": assignment.accepted_at,
        "completed_at": assignment.completed_at,
        "eta_minutes": assignment.eta_minutes,
        "eta_distance_km": assignment.eta_distance_km,
        "route_sequence": assignment.route_sequence,
        "failure_reason": assignment.failure_reason,
        "proof_note": assignment.proof_note,
        "order": {
            "id": order.id,
            "status": order.status,
            "total": order.total,
            "delivery_instructions": order.delivery_instructions,
            "items": items,
            "address": {
                "line1": address.line1,
                "line2": address.line2,
                "city": address.city,
                "lat": lat,
                "lng": lng,
            },
            "maps_geo_intent_url": maps_url,
        },
    }


def set_partner_availability(
    db: Session,
    *,
    user_id: uuid.UUID,
    is_available: bool,
) -> DeliveryPartner:
    partner = get_partner_for_user(db, user_id)
    partner.is_available = is_available
    db.commit()
    db.refresh(partner)
    return partner


def partner_profile_summary(db: Session, user_id: uuid.UUID) -> dict[str, Any]:
    partner = get_partner_for_user(db, user_id)
    user = db.query(User).filter(User.id == user_id).one()
    earnings = partner_earnings(db, partner.id)
    return {
        "user_id": user.id,
        "email": user.email,
        "display_name": user.display_name,
        "vehicle_type": partner.vehicle_type,
        "is_available": partner.is_available,
        "rating": partner.rating,
        "total_deliveries": partner.total_deliveries,
        "earnings_summary": earnings,
    }