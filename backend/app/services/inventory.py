"""Inventory locking, stock checks, adjustments, and movement audit."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.models import Inventory, InventoryMovement


def available_quantity(inv: Inventory) -> int:
    """Units that can be sold.

    Checkout decrements quantity_on_hand inside a row lock. reserved_quantity is
    not a hold in this version, so it must not reduce availability.
    """
    return max(0, inv.quantity_on_hand)


def get_inventory_for_update(
    db: Session,
    *,
    store_id: uuid.UUID,
    product_id: uuid.UUID,
) -> Inventory | None:
    return (
        db.query(Inventory)
        .filter(
            Inventory.store_id == store_id,
            Inventory.product_id == product_id,
        )
        .with_for_update()
        .one_or_none()
    )


def decrement_for_order(
    db: Session,
    *,
    store_id: uuid.UUID,
    product_id: uuid.UUID,
    quantity: int,
    order_id: uuid.UUID,
    actor_user_id: uuid.UUID | None,
) -> None:
    inv = get_inventory_for_update(db, store_id=store_id, product_id=product_id)
    if inv is None:
        raise ValueError("inventory_not_found")
    avail = available_quantity(inv)
    if quantity > avail:
        raise ValueError("insufficient_stock")
    inv.quantity_on_hand -= quantity
    db.add(
        InventoryMovement(
            store_id=store_id,
            product_id=product_id,
            quantity_delta=-quantity,
            reason="order_placed",
            reference_type="order",
            reference_id=order_id,
            created_by=actor_user_id,
        )
    )


def restore_for_cancel(
    db: Session,
    *,
    store_id: uuid.UUID,
    product_id: uuid.UUID,
    quantity: int,
    order_id: uuid.UUID,
    actor_user_id: uuid.UUID | None,
) -> None:
    inv = get_inventory_for_update(db, store_id=store_id, product_id=product_id)
    if inv is None:
        inv = Inventory(
            store_id=store_id,
            product_id=product_id,
            quantity_on_hand=0,
            reorder_level=5,
            reserved_quantity=0,
        )
        db.add(inv)
        db.flush()
    inv.quantity_on_hand += quantity
    db.add(
        InventoryMovement(
            store_id=store_id,
            product_id=product_id,
            quantity_delta=quantity,
            reason="order_cancelled",
            reference_type="order",
            reference_id=order_id,
            created_by=actor_user_id,
        )
    )


def adjust_inventory(
    db: Session,
    *,
    store_id: uuid.UUID,
    product_id: uuid.UUID,
    quantity_delta: int,
    reason: str,
    actor_user_id: uuid.UUID | None,
) -> Inventory:
    inv = get_inventory_for_update(db, store_id=store_id, product_id=product_id)
    if inv is None:
        inv = Inventory(
            store_id=store_id,
            product_id=product_id,
            quantity_on_hand=0,
            reorder_level=5,
            reserved_quantity=0,
        )
        db.add(inv)
        db.flush()
    new_qty = inv.quantity_on_hand + quantity_delta
    if new_qty < 0:
        raise ValueError("insufficient_stock")
    inv.quantity_on_hand = new_qty
    db.add(
        InventoryMovement(
            store_id=store_id,
            product_id=product_id,
            quantity_delta=quantity_delta,
            reason=reason,
            reference_type="admin_adjust",
            reference_id=None,
            created_by=actor_user_id,
        )
    )
    return inv