"""Customer and staff support tickets."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies import AuthContext, require_permission, require_role
from app.models.enums import UserRole
from app.services.access import TICKETS_WORK
from app.services.tickets import (
    add_customer_message,
    add_staff_message,
    create_ticket,
    customer_ticket,
    list_admin_tickets,
    list_customer_tickets,
    public_messages,
    set_ticket_status,
    ticket_summary,
)

router = APIRouter(tags=["support"])


class TicketCreateBody(BaseModel):
    category: str
    subject: str = Field(..., min_length=1, max_length=255)
    body: str = Field(..., min_length=1)
    order_id: uuid.UUID | None = None
    priority: str = "normal"


class MessageBody(BaseModel):
    body: str = Field(..., min_length=1)
    is_internal: bool = False


class TicketStatusBody(BaseModel):
    status: str
    assignee_user_id: uuid.UUID | None = None


def _public(ticket, messages) -> dict:
    return {
        "id": str(ticket.id),
        "order_id": str(ticket.order_id) if ticket.order_id else None,
        "category": ticket.category,
        "priority": ticket.priority,
        "status": ticket.status,
        "subject": ticket.subject,
        "created_at": ticket.created_at.isoformat(),
        "resolved_at": ticket.resolved_at.isoformat() if ticket.resolved_at else None,
        "messages": [
            {
                "id": str(message.id),
                "body": message.body,
                "is_internal": message.is_internal,
                "created_at": message.created_at.isoformat(),
            }
            for message in messages
        ],
    }


@router.post("/tickets")
def open_ticket(
    body: TicketCreateBody,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_role(UserRole.CUSTOMER.value)),
) -> dict:
    ticket = create_ticket(
        db,
        user_id=auth.user_id,
        order_id=body.order_id,
        category=body.category,
        subject=body.subject,
        body=body.body,
        priority=body.priority,
    )
    db.commit()
    ticket = customer_ticket(db, ticket_id=ticket.id, user_id=auth.user_id)
    return _public(ticket, public_messages(ticket))


@router.get("/tickets")
def my_tickets(
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_role(UserRole.CUSTOMER.value)),
) -> dict:
    rows = list_customer_tickets(db, auth.user_id)
    return {"items": [_public(row, []) for row in rows]}


@router.get("/tickets/{ticket_id}")
def get_my_ticket(
    ticket_id: uuid.UUID,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_role(UserRole.CUSTOMER.value)),
) -> dict:
    ticket = customer_ticket(db, ticket_id=ticket_id, user_id=auth.user_id)
    return _public(ticket, public_messages(ticket))


@router.post("/tickets/{ticket_id}/messages")
def reply_ticket(
    ticket_id: uuid.UUID,
    body: MessageBody,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_role(UserRole.CUSTOMER.value)),
) -> dict:
    add_customer_message(db, ticket_id=ticket_id, user_id=auth.user_id, body=body.body)
    db.commit()
    ticket = customer_ticket(db, ticket_id=ticket_id, user_id=auth.user_id)
    return _public(ticket, public_messages(ticket))


@router.get("/admin/tickets/summary")
def admin_ticket_summary(
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_permission(TICKETS_WORK)),
) -> dict:
    return ticket_summary(db)


@router.get("/admin/tickets")
def admin_tickets(
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_permission(TICKETS_WORK)),
    status_filter: str | None = None,
) -> dict:
    rows = list_admin_tickets(db, status_filter)
    return {"items": [_public(row, []) for row in rows]}


@router.get("/admin/tickets/{ticket_id}")
def admin_ticket(
    ticket_id: uuid.UUID,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_permission(TICKETS_WORK)),
) -> dict:
    from app.services.tickets import _ticket

    ticket = _ticket(db, ticket_id)
    return _public(ticket, list(ticket.messages))


@router.post("/admin/tickets/{ticket_id}/messages")
def admin_ticket_message(
    ticket_id: uuid.UUID,
    body: MessageBody,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_permission(TICKETS_WORK)),
) -> dict:
    from app.services.tickets import _ticket

    add_staff_message(
        db,
        ticket_id=ticket_id,
        author_user_id=auth.user_id,
        body=body.body,
        is_internal=body.is_internal,
    )
    db.commit()
    ticket = _ticket(db, ticket_id)
    return _public(ticket, list(ticket.messages))


@router.post("/admin/tickets/{ticket_id}/status")
def admin_ticket_status(
    ticket_id: uuid.UUID,
    body: TicketStatusBody,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_permission(TICKETS_WORK)),
) -> dict:
    ticket = set_ticket_status(
        db,
        ticket_id=ticket_id,
        actor_user_id=auth.user_id,
        new_status=body.status,
        assignee_user_id=body.assignee_user_id,
    )
    db.commit()
    return _public(ticket, public_messages(ticket))
