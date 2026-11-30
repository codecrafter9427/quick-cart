"""Choose an open store and move stock between stores."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import status
from sqlalchemy.orm import Session

from app.errors import http_error
from app.models import Address, Inventory, InventoryMovement, Order, Store, StoreServiceArea
from app.models.enums import OrderStatus
from app.services.audit import record_audit
from app.services.inventory import get_inventory_for_update
from app.services.serviceability import SERVICE_RADIUS_KM, _haversine_km

CLOSED_ORDER_STATUSES = (OrderStatus.DELIVERED.value, OrderStatus.CANCELLED.value)


def postal_codes_for(db: Session, store: Store) -> set[str]:
    codes = {part.strip() for part in (store.service_postal_codes or "").split(",") if part.strip()}
    rows = db.query(StoreServiceArea.postal_code).filter(StoreServiceArea.store_id == store.id).all()
    codes.update(row[0].strip() for row in rows if row[0])
    return codes


def store_covers(db: Session, store: Store, address: Address) -> bool:
    if not store.is_active or not store.is_open:
        return False
    if (address.postal_code or "").strip() in postal_codes_for(db, store):
        return True
    if address.lat is None or address.lng is None:
        return False
    return _haversine_km(address.lat, address.lng, store.lat, store.lng) <= SERVICE_RADIUS_KM


def _distance_km(store: Store, address: Address) -> float:
    if address.lat is None or address.lng is None:
        return 10_000.0
    return _haversine_km(address.lat, address.lng, store.lat, store.lng)


def resolve_browse_store(db: Session, store_id: uuid.UUID | None) -> Store:
    """Open store for catalog reads. An explicit id must be that open store."""
    if store_id is not None:
        store = (
            db.query(Store)
            .filter(Store.id == store_id, Store.is_active.is_(True), Store.is_open.is_(True))
            .one_or_none()
        )
        if store is None:
            raise http_error(status.HTTP_404_NOT_FOUND, "store_not_found", "Store not found or closed")
        return store
    store = (
        db.query(Store)
        .filter(Store.is_active.is_(True), Store.is_open.is_(True))
        .order_by(Store.created_at)
        .first()
    )
    if store is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "store_not_found", "No open store")
    return store


def choose_fulfillment_store(
    db: Session,
    *,
    address: Address,
    quantities: dict[uuid.UUID, int],
) -> Store:
    if not quantities:
        raise http_error(status.HTTP_400_BAD_REQUEST, "cart_empty", "Cart has no orderable items")

    stores = db.query(Store).filter(Store.is_active.is_(True), Store.is_open.is_(True)).all()
    ranked: list[tuple[float, str, Store]] = []
    for store in stores:
        if not store_covers(db, store, address):
            continue
        open_orders = (
            db.query(Order)
            .filter(Order.store_id == store.id, Order.status.notin_(CLOSED_ORDER_STATUSES))
            .count()
        )
        if store.capacity_orders is not None and open_orders >= store.capacity_orders:
            continue
        stock_ok = True
        for product_id, qty in quantities.items():
            inv = (
                db.query(Inventory)
                .filter(Inventory.store_id == store.id, Inventory.product_id == product_id)
                .one_or_none()
            )
            if inv is None or inv.quantity_on_hand < qty:
                stock_ok = False
                break
        if not stock_ok:
            continue
        ranked.append((_distance_km(store, address), store.code, store))

    if not ranked:
        raise http_error(
            status.HTTP_400_BAD_REQUEST,
            "no_serviceable_store",
            "No open store can fulfill this address with the current cart",
        )
    ranked.sort(key=lambda item: (item[0], item[1]))
    return ranked[0][2]


def transfer_stock(
    db: Session,
    *,
    source_store_id: uuid.UUID,
    dest_store_id: uuid.UUID,
    product_id: uuid.UUID,
    quantity: int,
    actor_user_id: uuid.UUID,
) -> tuple[Inventory, Inventory]:
    if quantity <= 0:
        raise http_error(status.HTTP_400_BAD_REQUEST, "invalid_quantity", "Transfer quantity must be positive")
    if source_store_id == dest_store_id:
        raise http_error(status.HTTP_400_BAD_REQUEST, "same_store", "Source and destination must differ")

    source = db.query(Store).filter(Store.id == source_store_id, Store.is_active.is_(True)).one_or_none()
    dest = db.query(Store).filter(Store.id == dest_store_id, Store.is_active.is_(True)).one_or_none()
    if source is None or dest is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "store_not_found", "Store not found")

    for store_id in sorted((source_store_id, dest_store_id), key=str):
        row = get_inventory_for_update(db, store_id=store_id, product_id=product_id)
        if row is None and store_id == dest_store_id:
            row = Inventory(
                store_id=dest_store_id,
                product_id=product_id,
                quantity_on_hand=0,
                reorder_level=5,
                reserved_quantity=0,
            )
            db.add(row)
            db.flush()
            get_inventory_for_update(db, store_id=dest_store_id, product_id=product_id)

    source_inv = get_inventory_for_update(db, store_id=source_store_id, product_id=product_id)
    dest_inv = get_inventory_for_update(db, store_id=dest_store_id, product_id=product_id)
    if source_inv is None or dest_inv is None:
        raise http_error(status.HTTP_400_BAD_REQUEST, "inventory_missing", "Source store has no inventory row")
    if source_inv.quantity_on_hand < quantity:
        raise http_error(
            status.HTTP_400_BAD_REQUEST,
            "insufficient_stock",
            "Source store does not have enough stock",
            {"available": source_inv.quantity_on_hand},
        )

    source_inv.quantity_on_hand -= quantity
    dest_inv.quantity_on_hand += quantity
    db.add(
        InventoryMovement(
            store_id=source_store_id,
            product_id=product_id,
            quantity_delta=-quantity,
            reason="transfer_out",
            reference_type="store",
            reference_id=dest_store_id,
            created_by=actor_user_id,
            created_at=datetime.now(timezone.utc),
        )
    )
    db.add(
        InventoryMovement(
            store_id=dest_store_id,
            product_id=product_id,
            quantity_delta=quantity,
            reason="transfer_in",
            reference_type="store",
            reference_id=source_store_id,
            created_by=actor_user_id,
            created_at=datetime.now(timezone.utc),
        )
    )
    record_audit(
        db,
        actor_user_id=actor_user_id,
        action="inventory.transfer",
        entity_type="inventory",
        entity_id=source_inv.id,
        details={
            "product_id": str(product_id),
            "source_store_id": str(source_store_id),
            "dest_store_id": str(dest_store_id),
            "quantity": quantity,
        },
    )
    return source_inv, dest_inv
