"""Deterministic signals for QuickCart AI — no LLM, no arbitrary SQL."""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.models import (
    Cart,
    CartItem,
    Category,
    DeliveryAssignment,
    Inventory,
    Order,
    OrderItem,
    Product,
    Store,
)
from app.models.enums import DeliveryAssignmentStatus, OrderStatus
from app.services.inventory import available_quantity

MEAL_KEYWORDS: dict[str, list[str]] = {
    "breakfast": ["dairy-bakery", "beverages", "packaged-food"],
    "lunch": ["grocery", "fruits-vegetables", "packaged-food"],
    "dinner": ["grocery", "fruits-vegetables", "dairy-bakery"],
    "snack": ["snacks"],
    "indian": ["grocery", "fruits-vegetables", "dairy-bakery"],
    "italian": ["packaged-food", "grocery"],
    "south indian": ["grocery", "fruits-vegetables", "dairy-bakery"],
    "pasta": ["packaged-food", "grocery"],
    "salad": ["fruits-vegetables", "dairy-bakery"],
    "coffee": ["beverages", "dairy-bakery"],
}

OPEN_ASSIGNMENT_STATUSES = (
    DeliveryAssignmentStatus.OFFERED.value,
    DeliveryAssignmentStatus.ACCEPTED.value,
    DeliveryAssignmentStatus.IN_PROGRESS.value,
)


def active_store(db: Session) -> Store | None:
    return db.query(Store).filter(Store.is_active.is_(True)).order_by(Store.code).first()


def _product_row(p: Product, inv: Inventory | None = None) -> dict[str, Any]:
    row: dict[str, Any] = {
        "product_id": str(p.id),
        "name": p.name,
        "slug": p.slug,
        "price": str(p.price),
        "unit_label": p.unit_label,
        "is_trending": p.is_trending,
        "category_id": str(p.category_id),
    }
    if inv is not None:
        avail = available_quantity(inv)
        row["quantity_on_hand"] = inv.quantity_on_hand
        row["available"] = avail
        row["reorder_level"] = inv.reorder_level
        row["is_low_stock"] = avail <= inv.reorder_level
    return row


def list_trending_products(db: Session, *, limit: int = 8) -> list[dict[str, Any]]:
    store = active_store(db)
    rows = (
        db.query(Product, Inventory)
        .outerjoin(
            Inventory,
            (Inventory.product_id == Product.id)
            & (Inventory.store_id == store.id if store else True),
        )
        .filter(Product.is_active.is_(True), Product.is_trending.is_(True))
        .order_by(Product.name)
        .limit(limit)
        .all()
    )
    return [_product_row(p, inv) for p, inv in rows]


def cart_context(db: Session, user_id: uuid.UUID) -> dict[str, Any]:
    cart = db.query(Cart).filter(Cart.user_id == user_id).one_or_none()
    if cart is None:
        return {"cart_item_count": 0, "product_ids": [], "subtotal_hint": "0"}
    items = db.query(CartItem).filter(CartItem.cart_id == cart.id).all()
    product_ids = [str(i.product_id) for i in items]
    subtotal = Decimal("0")
    for item in items:
        product = db.query(Product).filter(Product.id == item.product_id).one_or_none()
        if product:
            subtotal += product.price * item.quantity
    return {
        "cart_item_count": len(items),
        "product_ids": product_ids,
        "subtotal_hint": str(subtotal.quantize(Decimal("0.01"))),
        "store_id": str(cart.store_id),
    }


def build_recommendation_candidates(
    db: Session,
    *,
    user_id: uuid.UUID,
    limit: int = 6,
) -> list[dict[str, Any]]:
    ctx = cart_context(db, user_id)
    store = active_store(db)
    trending = list_trending_products(db, limit=limit)
    cart_ids = {pid for pid in ctx["product_ids"]}
    # Prefer trending not already in cart
    picked: list[dict[str, Any]] = []
    for row in trending:
        if row["product_id"] not in cart_ids:
            picked.append(row)
        if len(picked) >= limit:
            break
    if len(picked) < limit:
        extras = (
            db.query(Product)
            .filter(Product.is_active.is_(True))
            .order_by(Product.name)
            .limit(limit)
            .all()
        )
        for p in extras:
            if str(p.id) in cart_ids:
                continue
            if any(r["product_id"] == str(p.id) for r in picked):
                continue
            inv = None
            if store:
                inv = (
                    db.query(Inventory)
                    .filter(Inventory.store_id == store.id, Inventory.product_id == p.id)
                    .one_or_none()
                )
            picked.append(_product_row(p, inv))
            if len(picked) >= limit:
                break
    return picked[:limit]


def parse_nl_search(db: Session, query: str) -> dict[str, Any]:
    text = query.strip().lower()
    tokens = [t for t in re.split(r"[^\w]+", text) if t]
    filters: dict[str, Any] = {}
    product_ids: list[str] = []

    category = (
        db.query(Category)
        .filter(
            Category.is_active.is_(True),
            or_(
                Category.name.ilike(f"%{text}%"),
                Category.slug.ilike(f"%{text}%"),
                *[Category.slug.ilike(f"%{tok}%") for tok in tokens[:3]],
            ),
        )
        .order_by(Category.sort_order)
        .first()
    )
    if category is not None:
        filters["category_id"] = str(category.id)
        filters["category_slug"] = category.slug

    like_parts = [f"%{tok}%" for tok in tokens] or [f"%{text}%"]
    product_query = db.query(Product).filter(Product.is_active.is_(True))
    name_clauses = [Product.name.ilike(f"%{text}%"), *[Product.name.ilike(part) for part in like_parts]]
    product_query = product_query.filter(or_(*name_clauses))

    products = product_query.order_by(Product.is_trending.desc(), Product.name).limit(20).all()
    product_ids = [str(p.id) for p in products]
    if text and not filters.get("category_id"):
        filters["q"] = query.strip()

    sort = "name"
    if any(w in text for w in ("cheap", "lowest", "budget", "affordable")):
        sort = "price_asc"
    elif any(w in text for w in ("expensive", "premium", "high")):
        sort = "price_desc"
    filters["sort"] = sort

    return {
        "query": query.strip(),
        "filters": filters,
        "product_ids": product_ids,
        "match_count": len(product_ids),
    }


def meal_suggestion_products(db: Session, meal_or_cuisine: str, *, limit: int = 12) -> list[dict[str, Any]]:
    key = meal_or_cuisine.strip().lower()
    slugs: list[str] = []
    for pattern, cats in MEAL_KEYWORDS.items():
        if pattern in key or key in pattern:
            slugs.extend(cats)
    if not slugs:
        for tok in re.split(r"[^\w]+", key):
            if tok in MEAL_KEYWORDS:
                slugs.extend(MEAL_KEYWORDS[tok])
    if not slugs:
        slugs = ["grocery", "fruits-vegetables", "dairy-bakery"]

    store = active_store(db)
    categories = db.query(Category).filter(Category.slug.in_(list(dict.fromkeys(slugs)))).all()
    cat_ids = [c.id for c in categories]
    if not cat_ids:
        return list_trending_products(db, limit=limit)

    rows = (
        db.query(Product, Inventory)
        .outerjoin(
            Inventory,
            (Inventory.product_id == Product.id)
            & (Inventory.store_id == store.id if store else True),
        )
        .filter(Product.is_active.is_(True), Product.category_id.in_(cat_ids))
        .order_by(Product.is_trending.desc(), Product.name)
        .limit(limit)
        .all()
    )
    return [_product_row(p, inv) for p, inv in rows]


def list_low_stock(db: Session, *, limit: int = 25) -> list[dict[str, Any]]:
    store = active_store(db)
    if store is None:
        return []
    rows = (
        db.query(Inventory, Product)
        .join(Product, Product.id == Inventory.product_id)
        .filter(Inventory.store_id == store.id, Product.is_active.is_(True))
        .all()
    )
    low: list[dict[str, Any]] = []
    for inv, product in rows:
        avail = available_quantity(inv)
        if avail <= inv.reorder_level:
            row = _product_row(product, inv)
            row["gap_to_reorder"] = max(0, inv.reorder_level - avail)
            low.append(row)
    low.sort(key=lambda r: (r.get("available", 0), r["name"]))
    return low[:limit]


def sales_by_category(db: Session, *, lookback_days: int = 30) -> list[dict[str, Any]]:
    since = datetime.now(timezone.utc) - timedelta(days=lookback_days)
    rows = (
        db.query(
            Category.name,
            Category.slug,
            func.coalesce(func.sum(OrderItem.quantity), 0).label("units"),
            func.coalesce(func.sum(OrderItem.line_total), 0).label("revenue"),
        )
        .join(Product, Product.id == OrderItem.product_id)
        .join(Category, Category.id == Product.category_id)
        .join(Order, Order.id == OrderItem.order_id)
        .filter(
            Order.placed_at >= since,
            Order.status != OrderStatus.CANCELLED.value,
        )
        .group_by(Category.id, Category.name, Category.slug)
        .order_by(func.sum(OrderItem.line_total).desc())
        .all()
    )
    return [
        {
            "category": name,
            "slug": slug,
            "units_sold": int(units or 0),
            "revenue": str(Decimal(revenue or 0).quantize(Decimal("0.01"))),
        }
        for name, slug, units, revenue in rows
    ]


def product_sales_rank(db: Session, *, lookback_days: int = 30, limit: int = 15) -> list[dict[str, Any]]:
    since = datetime.now(timezone.utc) - timedelta(days=lookback_days)
    rows = (
        db.query(
            Product.id,
            Product.name,
            Product.slug,
            func.coalesce(func.sum(OrderItem.quantity), 0).label("units"),
            func.coalesce(func.sum(OrderItem.line_total), 0).label("revenue"),
        )
        .join(OrderItem, OrderItem.product_id == Product.id)
        .join(Order, Order.id == OrderItem.order_id)
        .filter(Order.placed_at >= since, Order.status != OrderStatus.CANCELLED.value)
        .group_by(Product.id, Product.name, Product.slug)
        .order_by(func.sum(OrderItem.quantity).desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "product_id": str(pid),
            "name": name,
            "slug": slug,
            "units_sold": int(units or 0),
            "revenue": str(Decimal(revenue or 0).quantize(Decimal("0.01"))),
        }
        for pid, name, slug, units, revenue in rows
    ]


def order_status_counts(db: Session) -> dict[str, int]:
    rows = db.query(Order.status, func.count(Order.id)).group_by(Order.status).all()
    return {status: int(count) for status, count in rows}


def demand_signals(db: Session, *, lookback_days: int = 30) -> dict[str, Any]:
    since = datetime.now(timezone.utc) - timedelta(days=lookback_days)
    order_count = (
        db.query(func.count(Order.id))
        .filter(Order.placed_at >= since, Order.status != OrderStatus.CANCELLED.value)
        .scalar()
        or 0
    )
    trending_count = (
        db.query(func.count(Product.id)).filter(Product.is_active.is_(True), Product.is_trending.is_(True)).scalar()
        or 0
    )
    low_stock = list_low_stock(db, limit=50)
    status_counts = order_status_counts(db)
    return {
        "lookback_days": lookback_days,
        "orders_in_window": int(order_count),
        "trending_sku_count": int(trending_count),
        "low_stock_count": len(low_stock),
        "order_status_counts": status_counts,
        "top_categories": sales_by_category(db, lookback_days=lookback_days)[:5],
    }


def draft_replenishment_lines(db: Session, *, limit: int = 20) -> list[dict[str, Any]]:
    """Suggested restock qty — draft only; caller must confirm before any write."""
    store = active_store(db)
    if store is None:
        return []
    low = list_low_stock(db, limit=limit)
    lines: list[dict[str, Any]] = []
    for row in low:
        avail = int(row.get("available", 0))
        reorder = int(row.get("reorder_level", 10))
        target = max(reorder * 3, reorder + 20)
        suggested = max(target - avail, reorder)
        lines.append(
            {
                "product_id": row["product_id"],
                "name": row["name"],
                "current_available": avail,
                "reorder_level": reorder,
                "suggested_restock_qty": suggested,
                "store_id": str(store.id),
            }
        )
    return lines


def open_assignment_counts(db: Session) -> dict[str, Any]:
    rows = (
        db.query(DeliveryAssignment.status, func.count(DeliveryAssignment.id))
        .filter(DeliveryAssignment.status.in_(OPEN_ASSIGNMENT_STATUSES))
        .group_by(DeliveryAssignment.status)
        .all()
    )
    by_status = {status: int(count) for status, count in rows}
    total_open = sum(by_status.values())
    return {"open_by_status": by_status, "open_total": total_open}


def delivery_workload_payload(db: Session) -> dict[str, Any]:
    assignments = open_assignment_counts(db)
    status_counts = order_status_counts(db)
    in_flight_orders = sum(
        status_counts.get(s, 0)
        for s in (
            OrderStatus.ASSIGNED.value,
            OrderStatus.PICKED_UP.value,
            OrderStatus.OUT_FOR_DELIVERY.value,
        )
    )
    store = active_store(db)
    eta = store.delivery_eta_minutes if store else 15
    return {
        "open_assignments": assignments,
        "in_flight_orders": in_flight_orders,
        "store_eta_minutes": eta,
        "orders_awaiting_dispatch": status_counts.get(OrderStatus.PACKED.value, 0)
        + status_counts.get(OrderStatus.ASSIGNED.value, 0),
    }


def ops_bottleneck_payload(db: Session) -> dict[str, Any]:
    counts = order_status_counts(db)
    picking = counts.get(OrderStatus.PICKING.value, 0)
    packed = counts.get(OrderStatus.PACKED.value, 0)
    assigned = counts.get(OrderStatus.ASSIGNED.value, 0)
    confirmed = counts.get(OrderStatus.CONFIRMED.value, 0)
    open_assign = open_assignment_counts(db)
    return {
        "order_pipeline": {
            "confirmed": confirmed,
            "picking": picking,
            "packed": packed,
            "assigned": assigned,
        },
        "open_assignments": open_assign,
        "low_stock_count": len(list_low_stock(db, limit=100)),
    }


def store_eta_context(db: Session) -> dict[str, Any]:
    store = active_store(db)
    if store is None:
        return {"eta_minutes": 15, "store_name": "QuickCart"}
    workload = delivery_workload_payload(db)
    base = store.delivery_eta_minutes
    load_penalty = min(20, workload["open_assignments"]["open_total"] * 2)
    eta = base + load_penalty
    return {
        "eta_minutes": eta,
        "base_eta_minutes": base,
        "store_name": store.name,
        "store_code": store.code,
        "load_penalty_minutes": load_penalty,
    }