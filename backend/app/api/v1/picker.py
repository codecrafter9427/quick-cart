"""Picker queue for confirmed orders at the picker's stores."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from app.api.v1.orders import _with_names
from app.db.session import get_db
from app.dependencies import AuthContext, require_permission
from app.models import Order
from app.schemas.order import OrderOut
from app.services.access import PICKING_WORK
from app.services.picking import list_queue, pack_order, pick_metrics, scan_barcode, start_pick, update_line

router = APIRouter(prefix="/picker", tags=["picker"])


class PickLineBody(BaseModel):
    action: str = Field(..., pattern="^(picked|missing|substituted)$")
    substituted_product_id: uuid.UUID | None = None


class ScanBody(BaseModel):
    barcode: str = Field(..., min_length=1, max_length=64)


class PickMetricsOut(BaseModel):
    packed_sessions: int
    lines_short: int
    average_duration_seconds: float | None


def _reload(db: Session, order_id: uuid.UUID) -> OrderOut:
    order = (
        db.query(Order)
        .options(joinedload(Order.items), joinedload(Order.payment))
        .filter(Order.id == order_id)
        .one()
    )
    return _with_names(db, [order])[0]


@router.get("/metrics", response_model=PickMetricsOut)
def picker_metrics(
    auth: AuthContext = Depends(require_permission(PICKING_WORK)),
    db: Session = Depends(get_db),
) -> PickMetricsOut:
    return PickMetricsOut.model_validate(pick_metrics(db, user_id=auth.user_id, role=auth.role))


@router.get("/orders", response_model=list[OrderOut])
def picker_queue(
    auth: AuthContext = Depends(require_permission(PICKING_WORK)),
    db: Session = Depends(get_db),
) -> list[OrderOut]:
    orders = list_queue(db, user_id=auth.user_id, role=auth.role)
    return _with_names(db, orders)


@router.post("/orders/{order_id}/start", response_model=OrderOut)
def picker_start(
    order_id: uuid.UUID,
    auth: AuthContext = Depends(require_permission(PICKING_WORK)),
    db: Session = Depends(get_db),
) -> OrderOut:
    order = start_pick(db, order_id=order_id, user_id=auth.user_id, role=auth.role)
    db.commit()
    return _reload(db, order.id)


@router.post("/orders/{order_id}/lines/{item_id}", response_model=OrderOut)
def picker_line(
    order_id: uuid.UUID,
    item_id: uuid.UUID,
    body: PickLineBody,
    auth: AuthContext = Depends(require_permission(PICKING_WORK)),
    db: Session = Depends(get_db),
) -> OrderOut:
    update_line(
        db,
        order_id=order_id,
        item_id=item_id,
        user_id=auth.user_id,
        role=auth.role,
        action=body.action,
        substituted_product_id=body.substituted_product_id,
    )
    db.commit()
    return _reload(db, order_id)


@router.post("/orders/{order_id}/scan", response_model=OrderOut)
def picker_scan(
    order_id: uuid.UUID,
    body: ScanBody,
    auth: AuthContext = Depends(require_permission(PICKING_WORK)),
    db: Session = Depends(get_db),
) -> OrderOut:
    scan_barcode(
        db,
        order_id=order_id,
        user_id=auth.user_id,
        role=auth.role,
        barcode=body.barcode,
    )
    db.commit()
    return _reload(db, order_id)


@router.post("/orders/{order_id}/pack", response_model=OrderOut)
def picker_pack(
    order_id: uuid.UUID,
    auth: AuthContext = Depends(require_permission(PICKING_WORK)),
    db: Session = Depends(get_db),
) -> OrderOut:
    order = pack_order(db, order_id=order_id, user_id=auth.user_id, role=auth.role)
    db.commit()
    return _reload(db, order.id)
