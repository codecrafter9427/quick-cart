"""SQL aggregates for operations reports. Expiry is not stored, so it is not charted."""

from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import func, text
from sqlalchemy.orm import Session

from app.models import CouponRedemption, Inventory, Order, OrderItem, Payment, PickSession
from app.models.enums import OrderStatus


def _money(value: object) -> str:
    return f"{Decimal(value or 0):.2f}"


def store_report(db: Session, store_id: uuid.UUID | None = None) -> dict:
    orders = db.query(Order)
    if store_id is not None:
        orders = orders.filter(Order.store_id == store_id)
    active = orders.filter(Order.status != OrderStatus.CANCELLED.value)
    delivered = orders.filter(Order.status == OrderStatus.DELIVERED.value)
    gmv = active.with_entities(func.coalesce(func.sum(Order.total), 0)).scalar()
    delivered_gmv = delivered.with_entities(func.coalesce(func.sum(Order.total), 0)).scalar()
    delivered_count = delivered.count()
    order_count = orders.count()
    cancelled_count = orders.filter(Order.status == OrderStatus.CANCELLED.value).count()
    pending_count = orders.filter(
        Order.status.notin_([OrderStatus.DELIVERED.value, OrderStatus.CANCELLED.value])
    ).count()
    refunds = (
        db.query(func.coalesce(func.sum(Payment.refunded_amount), 0))
        .join(Order, Order.id == Payment.order_id)
        .filter(Order.status == OrderStatus.DELIVERED.value)
    )
    if store_id is not None:
        refunds = refunds.filter(Order.store_id == store_id)
    refund_total = refunds.scalar()
    refunded_orders = (
        db.query(func.count(Payment.id))
        .join(Order, Order.id == Payment.order_id)
        .filter(Order.status == OrderStatus.DELIVERED.value, Payment.refunded_amount > 0)
    )
    if store_id is not None:
        refunded_orders = refunded_orders.filter(Order.store_id == store_id)
    refunded_count = int(refunded_orders.scalar() or 0)
    users = active.with_entities(Order.user_id, func.count(Order.id).label("n")).group_by(Order.user_id).subquery()
    buyers = db.query(func.count()).select_from(users).scalar() or 0
    repeat_buyers = db.query(func.count()).select_from(users).filter(users.c.n >= 2).scalar() or 0
    demand = (
        db.query(OrderItem.product_name, func.sum(OrderItem.quantity))
        .join(Order, Order.id == OrderItem.order_id)
        .filter(Order.status != OrderStatus.CANCELLED.value)
    )
    if store_id is not None:
        demand = demand.filter(Order.store_id == store_id)
    demand_rows = demand.group_by(OrderItem.product_name).order_by(func.sum(OrderItem.quantity).desc()).limit(10).all()
    stock = db.query(Inventory)
    if store_id is not None:
        stock = stock.filter(Inventory.store_id == store_id)
    low_stock = stock.filter(Inventory.quantity_on_hand <= Inventory.reorder_level).count()
    picker = db.query(func.avg(func.extract("epoch", PickSession.packed_at - PickSession.started_at))).join(
        Order, Order.id == PickSession.order_id
    ).filter(PickSession.packed_at.isnot(None))
    if store_id is not None:
        picker = picker.filter(Order.store_id == store_id)
    picker_seconds = picker.scalar()
    on_time_sql = """
        SELECT count(*) FILTER (
            WHERE da.status = 'delivered'
              AND da.completed_at IS NOT NULL
              AND da.eta_minutes IS NOT NULL
              AND da.completed_at <= da.offered_at + (da.eta_minutes * interval '1 minute')
        ),
        count(*) FILTER (WHERE da.status = 'delivered')
        FROM delivery_assignments da
        JOIN orders o ON o.id = da.order_id
        WHERE (CAST(:store_id AS uuid) IS NULL OR o.store_id = CAST(:store_id AS uuid))
    """
    on_time, delivered_assignments = db.execute(text(on_time_sql), {"store_id": store_id}).one()
    redemptions = db.query(func.count(CouponRedemption.id))
    if store_id is not None:
        redemptions = redemptions.join(Order, Order.id == CouponRedemption.order_id).filter(Order.store_id == store_id)
    cohort_sql = """
        WITH firsts AS (
            SELECT user_id, date_trunc('week', min(placed_at)) AS week, count(*) AS n
            FROM orders
            WHERE status <> 'cancelled' AND (CAST(:store_id AS uuid) IS NULL OR store_id = CAST(:store_id AS uuid))
            GROUP BY user_id
        )
        SELECT week, count(*) AS buyers,
               count(*) FILTER (WHERE n >= 2) AS repeats
        FROM firsts
        GROUP BY week
        ORDER BY week
    """
    cohorts = [
        {"week": row.week.date().isoformat() if row.week is not None else None, "buyers": int(row.buyers), "repeats": int(row.repeats)}
        for row in db.execute(text(cohort_sql), {"store_id": store_id})
    ]
    net = Decimal(delivered_gmv or 0) - Decimal(refund_total or 0)
    aov = (Decimal(delivered_gmv or 0) / delivered_count) if delivered_count else Decimal("0")
    return {
        "gmv": _money(gmv),
        "net_revenue": _money(net),
        "aov": _money(aov),
        "order_count": int(order_count),
        "delivered_count": int(delivered_count),
        "pending_count": int(pending_count),
        "cancellation_rate": (cancelled_count / order_count) if order_count else 0,
        "refund_rate": (refunded_count / delivered_count) if delivered_count else 0,
        "repeat_rate": (int(repeat_buyers) / int(buyers)) if buyers else 0,
        "product_demand": [{"name": name, "quantity": int(qty)} for name, qty in demand_rows],
        "low_stock_skus": int(low_stock),
        "picker_average_seconds": float(picker_seconds or 0),
        "deliveries_on_time": int(on_time or 0),
        "deliveries_completed": int(delivered_assignments or 0),
        "coupon_redemptions": int(redemptions.scalar() or 0),
        "cohorts": cohorts,
        "expiry_note": "Expiry and wastage are not captured.",
    }
