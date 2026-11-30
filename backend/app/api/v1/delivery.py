"""Delivery partner APIs."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.dependencies import AuthContext, require_role
from app.db.session import get_db
from app.errors import http_error
from app.models import DeliveryAssignment
from app.models.enums import UserRole
from app.schemas.delivery import (
    AssignmentDetailOut,
    AssignmentListResponse,
    AvailabilityBody,
    EarningsOut,
    FailureBody,
    PartnerMeOut,
    PartnerStatusBody,
)
from app.services.delivery import (
    accept_assignment,
    assignment_detail_payload,
    fail_assignment,
    get_partner_for_user,
    partner_earnings,
    partner_profile_summary,
    partner_update_delivery_status,
    reject_assignment,
    set_partner_availability,
)

router = APIRouter(prefix="/delivery", tags=["delivery"])


def _detail_out(db: Session, assignment: DeliveryAssignment) -> AssignmentDetailOut:
    payload = assignment_detail_payload(db, assignment)
    return AssignmentDetailOut.model_validate(payload)


@router.get("/me", response_model=PartnerMeOut)
def delivery_me(
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_role(UserRole.DELIVERY_PARTNER.value)),
) -> PartnerMeOut:
    summary = partner_profile_summary(db, auth.user_id)
    return PartnerMeOut.model_validate(summary)


@router.patch("/me/availability", response_model=PartnerMeOut)
def patch_availability(
    body: AvailabilityBody,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_role(UserRole.DELIVERY_PARTNER.value)),
) -> PartnerMeOut:
    set_partner_availability(db, user_id=auth.user_id, is_available=body.is_available)
    summary = partner_profile_summary(db, auth.user_id)
    return PartnerMeOut.model_validate(summary)


@router.get("/assignments", response_model=AssignmentListResponse)
def list_assignments(
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_role(UserRole.DELIVERY_PARTNER.value)),
    status_filter: str | None = Query(None, alias="status"),
) -> AssignmentListResponse:
    partner = get_partner_for_user(db, auth.user_id)
    query = db.query(DeliveryAssignment).filter(DeliveryAssignment.partner_id == partner.id)
    if status_filter:
        query = query.filter(DeliveryAssignment.status == status_filter)
    if not status_filter:
        from app.services.order_fsm import ACTIVE_ASSIGNMENT_STATUSES

        query = query.filter(DeliveryAssignment.status.in_(ACTIVE_ASSIGNMENT_STATUSES))
    rows = query.order_by(DeliveryAssignment.offered_at.desc()).limit(50).all()
    return AssignmentListResponse(items=[_detail_out(db, r) for r in rows])


@router.get("/assignments/{assignment_id}", response_model=AssignmentDetailOut)
def get_assignment(
    assignment_id: uuid.UUID,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_role(UserRole.DELIVERY_PARTNER.value)),
) -> AssignmentDetailOut:
    partner = get_partner_for_user(db, auth.user_id)
    assignment = db.query(DeliveryAssignment).filter(DeliveryAssignment.id == assignment_id).one_or_none()
    if assignment is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "assignment_not_found", "Assignment not found")
    if assignment.partner_id != partner.id:
        raise http_error(status.HTTP_403_FORBIDDEN, "forbidden", "Not your assignment")
    return _detail_out(db, assignment)


@router.post("/assignments/{assignment_id}/accept", response_model=AssignmentDetailOut)
def accept(
    assignment_id: uuid.UUID,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_role(UserRole.DELIVERY_PARTNER.value)),
) -> AssignmentDetailOut:
    assignment = accept_assignment(db, assignment_id=assignment_id, partner_user_id=auth.user_id)
    return _detail_out(db, assignment)


@router.post("/assignments/{assignment_id}/reject")
def reject(
    assignment_id: uuid.UUID,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_role(UserRole.DELIVERY_PARTNER.value)),
) -> dict:
    order = reject_assignment(db, assignment_id=assignment_id, partner_user_id=auth.user_id)
    return {
        "order_id": str(order.id),
        "order_status": order.status,
        "assignment_status": "rejected",
        "assignment_removed": False,
    }


@router.post("/assignments/{assignment_id}/status", response_model=AssignmentDetailOut)
def partner_status_update(
    assignment_id: uuid.UUID,
    body: PartnerStatusBody,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_role(UserRole.DELIVERY_PARTNER.value)),
) -> AssignmentDetailOut:
    assignment = partner_update_delivery_status(
        db,
        assignment_id=assignment_id,
        partner_user_id=auth.user_id,
        status_value=body.status,
        lat=body.lat,
        lng=body.lng,
        note=body.note,
        proof_photo_url=body.proof_photo_url,
    )
    return _detail_out(db, assignment)


@router.post("/assignments/{assignment_id}/fail")
def partner_fail(
    assignment_id: uuid.UUID,
    body: FailureBody,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_role(UserRole.DELIVERY_PARTNER.value)),
) -> dict:
    assignment = fail_assignment(
        db,
        assignment_id=assignment_id,
        actor_user_id=auth.user_id,
        reason=body.reason,
        partner_user_id=auth.user_id,
    )
    return {
        "assignment_id": str(assignment.id),
        "status": assignment.status,
        "failure_reason": assignment.failure_reason,
        "order_id": str(assignment.order_id),
    }


@router.get("/history", response_model=AssignmentListResponse)
def delivery_history(
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_role(UserRole.DELIVERY_PARTNER.value)),
) -> AssignmentListResponse:
    from app.models.enums import DeliveryAssignmentStatus

    partner = get_partner_for_user(db, auth.user_id)
    rows = (
        db.query(DeliveryAssignment)
        .filter(
            DeliveryAssignment.partner_id == partner.id,
            DeliveryAssignment.status.in_(
                (
                    DeliveryAssignmentStatus.COMPLETED.value,
                    DeliveryAssignmentStatus.REJECTED.value,
                    DeliveryAssignmentStatus.FAILED.value,
                )
            ),
        )
        .order_by(DeliveryAssignment.offered_at.desc())
        .limit(50)
        .all()
    )
    return AssignmentListResponse(items=[_detail_out(db, r) for r in rows])


@router.get("/earnings", response_model=EarningsOut)
def delivery_earnings(
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_role(UserRole.DELIVERY_PARTNER.value)),
) -> EarningsOut:
    partner = get_partner_for_user(db, auth.user_id)
    data = partner_earnings(db, partner.id)
    return EarningsOut.model_validate(data)