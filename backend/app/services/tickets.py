"""Support tickets. Customers never receive internal notes."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from statistics import median

from fastapi import status
from sqlalchemy.orm import Session, joinedload

from app.errors import http_error
from app.models import Order, SupportTicket, TicketMessage
from app.services.audit import record_audit

TICKET_CATEGORIES = frozenset(
    {"missing_item", "damaged_item", "cancellation_request", "refund_request", "delivery_issue"}
)
TICKET_STATUSES = frozenset({"open", "pending", "resolved"})


def _ticket(db: Session, ticket_id: uuid.UUID) -> SupportTicket:
    ticket = (
        db.query(SupportTicket)
        .options(joinedload(SupportTicket.messages))
        .filter(SupportTicket.id == ticket_id)
        .one_or_none()
    )
    if ticket is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "ticket_not_found", "Ticket not found")
    return ticket


def create_ticket(
    db: Session,
    *,
    user_id: uuid.UUID,
    order_id: uuid.UUID | None,
    category: str,
    subject: str,
    body: str,
    priority: str = "normal",
) -> SupportTicket:
    if category not in TICKET_CATEGORIES:
        raise http_error(status.HTTP_400_BAD_REQUEST, "invalid_category", "Unknown ticket category")
    if order_id is not None:
        order = db.query(Order).filter(Order.id == order_id, Order.user_id == user_id).one_or_none()
        if order is None:
            raise http_error(status.HTTP_404_NOT_FOUND, "order_not_found", "Order not found")
    ticket = SupportTicket(
        user_id=user_id,
        order_id=order_id,
        category=category,
        priority=priority if priority in {"low", "normal", "high"} else "normal",
        status="open",
        subject=subject.strip() or category,
    )
    db.add(ticket)
    db.flush()
    db.add(TicketMessage(ticket_id=ticket.id, author_user_id=user_id, body=body.strip(), is_internal=False))
    record_audit(
        db,
        actor_user_id=user_id,
        action="ticket.opened",
        entity_type="support_ticket",
        entity_id=ticket.id,
        details={"category": category, "order_id": str(order_id) if order_id else None},
    )
    return ticket


def list_customer_tickets(db: Session, user_id: uuid.UUID) -> list[SupportTicket]:
    return (
        db.query(SupportTicket)
        .filter(SupportTicket.user_id == user_id)
        .order_by(SupportTicket.created_at.desc())
        .limit(50)
        .all()
    )


def customer_ticket(db: Session, *, ticket_id: uuid.UUID, user_id: uuid.UUID) -> SupportTicket:
    ticket = _ticket(db, ticket_id)
    if ticket.user_id != user_id:
        raise http_error(status.HTTP_403_FORBIDDEN, "forbidden", "Not your ticket")
    return ticket


def public_messages(ticket: SupportTicket) -> list[TicketMessage]:
    return [message for message in ticket.messages if not message.is_internal]


def add_customer_message(db: Session, *, ticket_id: uuid.UUID, user_id: uuid.UUID, body: str) -> TicketMessage:
    ticket = customer_ticket(db, ticket_id=ticket_id, user_id=user_id)
    if ticket.status == "resolved":
        raise http_error(status.HTTP_400_BAD_REQUEST, "ticket_resolved", "This ticket is resolved")
    message = TicketMessage(ticket_id=ticket.id, author_user_id=user_id, body=body.strip(), is_internal=False)
    db.add(message)
    return message


def list_admin_tickets(db: Session, status_filter: str | None) -> list[SupportTicket]:
    query = db.query(SupportTicket).order_by(SupportTicket.created_at.desc())
    if status_filter:
        query = query.filter(SupportTicket.status == status_filter)
    return query.limit(100).all()


def add_staff_message(
    db: Session,
    *,
    ticket_id: uuid.UUID,
    author_user_id: uuid.UUID,
    body: str,
    is_internal: bool,
) -> TicketMessage:
    ticket = _ticket(db, ticket_id)
    message = TicketMessage(
        ticket_id=ticket.id,
        author_user_id=author_user_id,
        body=body.strip(),
        is_internal=is_internal,
    )
    db.add(message)
    record_audit(
        db,
        actor_user_id=author_user_id,
        action="ticket.note" if is_internal else "ticket.reply",
        entity_type="support_ticket",
        entity_id=ticket.id,
        details={"is_internal": is_internal},
    )
    return message


def set_ticket_status(
    db: Session,
    *,
    ticket_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    new_status: str,
    assignee_user_id: uuid.UUID | None = None,
) -> SupportTicket:
    if new_status not in TICKET_STATUSES:
        raise http_error(status.HTTP_400_BAD_REQUEST, "invalid_status", "Unknown ticket status")
    ticket = _ticket(db, ticket_id)
    previous = ticket.status
    ticket.status = new_status
    if assignee_user_id is not None:
        ticket.assignee_user_id = assignee_user_id
    if new_status == "resolved":
        ticket.resolved_at = datetime.now(timezone.utc)
    record_audit(
        db,
        actor_user_id=actor_user_id,
        action="ticket.status",
        entity_type="support_ticket",
        entity_id=ticket.id,
        details={"from": previous, "to": new_status},
    )
    return ticket


def ticket_summary(db: Session) -> dict:
    open_count = db.query(SupportTicket).filter(SupportTicket.status != "resolved").count()
    resolved = (
        db.query(SupportTicket)
        .filter(SupportTicket.status == "resolved", SupportTicket.resolved_at.is_not(None))
        .all()
    )
    durations = [
        (row.resolved_at - row.created_at).total_seconds()
        for row in resolved
        if row.resolved_at is not None
    ]
    return {
        "open_tickets": open_count,
        "resolved_tickets": len(resolved),
        "median_resolve_seconds": float(median(durations)) if durations else None,
    }
