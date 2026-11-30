"""Permission and store-scope checks. Admin bypasses store filters."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.models import RolePermission, UserStoreAccess
from app.models.enums import UserRole

STORES_READ = "stores.read"
STORES_MANAGE = "stores.manage"
INVENTORY_READ = "inventory.read"
INVENTORY_TRANSFER = "inventory.transfer"
ORDERS_READ = "orders.read"
PICKING_WORK = "picking.work"
TICKETS_READ = "tickets.read"
TICKETS_WORK = "tickets.work"

ROLE_PERMISSIONS: dict[str, tuple[str, ...]] = {
    UserRole.ADMIN.value: (
        STORES_READ,
        STORES_MANAGE,
        INVENTORY_READ,
        INVENTORY_TRANSFER,
        ORDERS_READ,
        PICKING_WORK,
        TICKETS_READ,
        TICKETS_WORK,
    ),
    UserRole.SUPPORT_AGENT.value: (TICKETS_READ, TICKETS_WORK, ORDERS_READ),
    UserRole.STORE_MANAGER.value: (STORES_READ, INVENTORY_READ, ORDERS_READ),
    UserRole.INVENTORY_MANAGER.value: (INVENTORY_READ, INVENTORY_TRANSFER),
    UserRole.PICKER.value: (ORDERS_READ, PICKING_WORK),
}


def role_has_permission(db: Session, role: str, permission: str) -> bool:
    row = (
        db.query(RolePermission.id)
        .filter(RolePermission.role == role, RolePermission.permission == permission)
        .first()
    )
    return row is not None


def allowed_store_ids(db: Session, *, user_id: uuid.UUID, role: str) -> set[uuid.UUID] | None:
    """None means every store. Other roles only see rows in user_store_access."""
    if role == UserRole.ADMIN.value:
        return None
    rows = db.query(UserStoreAccess.store_id).filter(UserStoreAccess.user_id == user_id).all()
    return {row[0] for row in rows}


def store_in_scope(db: Session, *, user_id: uuid.UUID, role: str, store_id: uuid.UUID) -> bool:
    allowed = allowed_store_ids(db, user_id=user_id, role=role)
    return allowed is None or store_id in allowed
