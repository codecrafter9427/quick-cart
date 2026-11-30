"""Store list, performance, and stock transfers."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies import AuthContext, require_permission
from app.errors import http_error
from app.models import Inventory, Order, Store, StoreServiceArea
from app.models.enums import OrderStatus
from app.services.access import INVENTORY_TRANSFER, STORES_MANAGE, STORES_READ, allowed_store_ids, store_in_scope
from app.services.fulfillment import transfer_stock

router = APIRouter(prefix="/admin", tags=["admin-stores"])


class StoreOut(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    is_open: bool
    is_active: bool
    capacity_orders: int
    timezone: str
    service_postal_codes: str | None = None


class StoreCreateBody(BaseModel):
    name: str = Field(..., min_length=2, max_length=255)
    code: str = Field(..., min_length=2, max_length=32)
    address_text: str = Field(..., min_length=4, max_length=512)
    lat: float
    lng: float
    service_postal_codes: str = ""
    capacity_orders: int = Field(default=500, ge=0, le=100000)
    is_open: bool = True
    delivery_eta_minutes: int = Field(default=15, ge=5, le=180)


class StorePatchBody(BaseModel):
    is_open: bool | None = None
    capacity_orders: int | None = Field(default=None, ge=0, le=100000)
    name: str | None = Field(default=None, min_length=2, max_length=255)
    service_postal_codes: str | None = None


class TransferBody(BaseModel):
    source_store_id: uuid.UUID
    dest_store_id: uuid.UUID
    product_id: uuid.UUID
    quantity: int = Field(..., ge=1, le=10000)


class TransferOut(BaseModel):
    source_on_hand: int
    dest_on_hand: int


class PerformanceOut(BaseModel):
    store_id: uuid.UUID
    orders_today: int
    open_orders: int
    low_stock: int
    cancellations_today: int


def _visible(db: Session, auth: AuthContext) -> list[Store]:
    query = db.query(Store).filter(Store.is_active.is_(True)).order_by(Store.code)
    allowed = allowed_store_ids(db, user_id=auth.user_id, role=auth.role)
    if allowed is not None:
        if not allowed:
            return []
        query = query.filter(Store.id.in_(allowed))
    return query.all()


@router.post("/stores", response_model=StoreOut, status_code=status.HTTP_201_CREATED)
def create_store(
    body: StoreCreateBody,
    auth: AuthContext = Depends(require_permission(STORES_MANAGE)),
    db: Session = Depends(get_db),
) -> Store:
    code = body.code.strip().upper()
    if db.query(Store.id).filter(Store.code == code).first():
        raise http_error(status.HTTP_409_CONFLICT, "store_code_taken", "Store code already exists")
    store = Store(
        name=body.name.strip(),
        code=code,
        address_text=body.address_text.strip(),
        lat=Decimal(str(body.lat)),
        lng=Decimal(str(body.lng)),
        is_active=True,
        is_open=body.is_open,
        capacity_orders=body.capacity_orders,
        timezone="Asia/Kolkata",
        delivery_eta_minutes=body.delivery_eta_minutes,
        service_postal_codes=body.service_postal_codes.strip() or None,
    )
    db.add(store)
    db.flush()
    for postal in {part.strip() for part in body.service_postal_codes.split(",") if part.strip()}:
        db.add(StoreServiceArea(store_id=store.id, postal_code=postal))
    db.commit()
    db.refresh(store)
    _ = auth
    return store


@router.get("/stores", response_model=list[StoreOut])
def list_stores(
    auth: AuthContext = Depends(require_permission(STORES_READ)),
    db: Session = Depends(get_db),
) -> list[Store]:
    return _visible(db, auth)


@router.patch("/stores/{store_id}", response_model=StoreOut)
def patch_store(
    store_id: uuid.UUID,
    body: StorePatchBody,
    auth: AuthContext = Depends(require_permission(STORES_MANAGE)),
    db: Session = Depends(get_db),
) -> Store:
    if not store_in_scope(db, user_id=auth.user_id, role=auth.role, store_id=store_id):
        raise http_error(status.HTTP_403_FORBIDDEN, "forbidden", "Store is outside your access")
    store = db.query(Store).filter(Store.id == store_id).one_or_none()
    if store is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "store_not_found", "Store not found")
    if body.is_open is not None:
        store.is_open = body.is_open
    if body.capacity_orders is not None:
        store.capacity_orders = body.capacity_orders
    if body.name is not None:
        store.name = body.name.strip()
    if body.service_postal_codes is not None:
        store.service_postal_codes = body.service_postal_codes.strip() or None
        db.query(StoreServiceArea).filter(StoreServiceArea.store_id == store.id).delete()
        for postal in {part.strip() for part in body.service_postal_codes.split(",") if part.strip()}:
            db.add(StoreServiceArea(store_id=store.id, postal_code=postal))
    db.commit()
    db.refresh(store)
    return store


@router.get("/stores/{store_id}/performance", response_model=PerformanceOut)
def store_performance(
    store_id: uuid.UUID,
    auth: AuthContext = Depends(require_permission(STORES_READ)),
    db: Session = Depends(get_db),
) -> PerformanceOut:
    if not store_in_scope(db, user_id=auth.user_id, role=auth.role, store_id=store_id):
        raise http_error(status.HTTP_403_FORBIDDEN, "forbidden", "Store is outside your access")
    store = db.query(Store.id).filter(Store.id == store_id).one_or_none()
    if store is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "store_not_found", "Store not found")
    start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    orders_today = (
        db.query(Order).filter(Order.store_id == store_id, Order.placed_at >= start).count()
    )
    open_orders = (
        db.query(Order)
        .filter(
            Order.store_id == store_id,
            Order.status.notin_((OrderStatus.DELIVERED.value, OrderStatus.CANCELLED.value)),
        )
        .count()
    )
    low_stock = (
        db.query(Inventory)
        .filter(Inventory.store_id == store_id, Inventory.quantity_on_hand <= Inventory.reorder_level)
        .count()
    )
    cancellations = (
        db.query(Order)
        .filter(
            Order.store_id == store_id,
            Order.status == OrderStatus.CANCELLED.value,
            Order.cancelled_at.is_not(None),
            Order.cancelled_at >= start,
        )
        .count()
    )
    return PerformanceOut(
        store_id=store_id,
        orders_today=orders_today,
        open_orders=open_orders,
        low_stock=low_stock,
        cancellations_today=cancellations,
    )


@router.post("/inventory/transfer", response_model=TransferOut)
def transfer_inventory(
    body: TransferBody,
    auth: AuthContext = Depends(require_permission(INVENTORY_TRANSFER)),
    db: Session = Depends(get_db),
) -> TransferOut:
    for store_id in (body.source_store_id, body.dest_store_id):
        if not store_in_scope(db, user_id=auth.user_id, role=auth.role, store_id=store_id):
            raise http_error(status.HTTP_403_FORBIDDEN, "forbidden", "Store is outside your access")
    source, dest = transfer_stock(
        db,
        source_store_id=body.source_store_id,
        dest_store_id=body.dest_store_id,
        product_id=body.product_id,
        quantity=body.quantity,
        actor_user_id=auth.user_id,
    )
    db.commit()
    return TransferOut(source_on_hand=source.quantity_on_hand, dest_on_hand=dest.quantity_on_hand)
