"""Cart load, upsert, totals with live product prices and stock."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy.orm import Session, joinedload

from app.models import Cart, CartItem, Inventory, Product, Store
from app.services.inventory import available_quantity
from app.services.pricing import compute_breakdown, validate_coupon


@dataclass
class CartLine:
    product_id: uuid.UUID
    product_name: str
    unit_label: str
    unit_price: Decimal
    quantity: int
    line_total: Decimal
    available: int
    out_of_stock: bool
    image_url: str | None


@dataclass
class CartSnapshot:
    cart_id: uuid.UUID
    store_id: uuid.UUID
    items: list[CartLine]
    warnings: list[str]
    breakdown: object  # PricingBreakdown


def get_or_create_cart(db: Session, user_id: uuid.UUID, store_id: uuid.UUID | None = None) -> Cart:
    cart = (
        db.query(Cart)
        .options(joinedload(Cart.items))
        .filter(Cart.user_id == user_id)
        .one_or_none()
    )
    if cart is not None:
        if store_id is not None and cart.store_id != store_id:
            cart.store_id = store_id
        return cart

    if store_id is None:
        store = db.query(Store).filter(Store.is_active.is_(True)).order_by(Store.created_at).first()
        if store is None:
            raise ValueError("no_active_store")
        store_id = store.id

    cart = Cart(user_id=user_id, store_id=store_id)
    db.add(cart)
    db.flush()
    return cart


def upsert_cart_item(
    db: Session,
    cart: Cart,
    product_id: uuid.UUID,
    quantity: int,
) -> None:
    product = db.query(Product).filter(Product.id == product_id, Product.is_active.is_(True)).one_or_none()
    if product is None:
        raise ValueError("product_not_found")

    existing = (
        db.query(CartItem)
        .filter(CartItem.cart_id == cart.id, CartItem.product_id == product_id)
        .one_or_none()
    )
    if quantity <= 0:
        if existing is not None:
            db.delete(existing)
        return

    if existing is None:
        db.add(CartItem(cart_id=cart.id, product_id=product_id, quantity=quantity))
    else:
        existing.quantity = quantity


def clear_cart(db: Session, cart: Cart) -> None:
    db.query(CartItem).filter(CartItem.cart_id == cart.id).delete()


def build_cart_snapshot(
    db: Session,
    cart: Cart,
    *,
    coupon_code: str | None = None,
) -> CartSnapshot:
    items_rows = (
        db.query(CartItem)
        .filter(CartItem.cart_id == cart.id)
        .all()
    )
    product_ids = [r.product_id for r in items_rows]
    products = {p.id: p for p in db.query(Product).filter(Product.id.in_(product_ids)).all()} if product_ids else {}

    inv_map: dict[uuid.UUID, Inventory] = {}
    if product_ids:
        for inv in db.query(Inventory).filter(
            Inventory.store_id == cart.store_id,
            Inventory.product_id.in_(product_ids),
        ):
            inv_map[inv.product_id] = inv

    lines: list[CartLine] = []
    warnings: list[str] = []
    subtotal = Decimal("0")

    for row in items_rows:
        product = products.get(row.product_id)
        if product is None:
            warnings.append(f"Product {row.product_id} is no longer available")
            continue
        inv = inv_map.get(row.product_id)
        avail = available_quantity(inv) if inv else 0
        oos = avail <= 0
        effective_qty = min(row.quantity, avail) if not oos else 0
        unit_price = product.price
        line_total = unit_price * effective_qty if not oos else Decimal("0")
        if row.quantity > avail and not oos:
            warnings.append(f"Only {avail} units of {product.name} available")
        elif oos:
            warnings.append(f"{product.name} is out of stock")
        subtotal += line_total
        lines.append(
            CartLine(
                product_id=product.id,
                product_name=product.name,
                unit_label=product.unit_label,
                unit_price=unit_price,
                quantity=row.quantity,
                line_total=line_total,
                available=avail,
                out_of_stock=oos,
                image_url=product.image_url,
            )
        )

    discount = Decimal("0")
    coupon_id_str: str | None = None
    applied_code: str | None = None
    if coupon_code:
        coupon, discount = validate_coupon(db, coupon_code, subtotal, raise_on_invalid=False)
        if coupon is not None:
            coupon_id_str = str(coupon.id)
            applied_code = coupon.code

    breakdown = compute_breakdown(
        subtotal,
        discount,
        coupon_code=applied_code,
        coupon_id=coupon_id_str,
    )

    return CartSnapshot(
        cart_id=cart.id,
        store_id=cart.store_id,
        items=lines,
        warnings=warnings,
        breakdown=breakdown,
    )


def orderable_lines(snapshot: CartSnapshot) -> list[CartLine]:
    """Lines that contribute to a real order (in stock, qty capped)."""
    result: list[CartLine] = []
    for line in snapshot.items:
        if line.out_of_stock:
            continue
        qty = min(line.quantity, line.available)
        if qty <= 0:
            continue
        result.append(
            CartLine(
                product_id=line.product_id,
                product_name=line.product_name,
                unit_label=line.unit_label,
                unit_price=line.unit_price,
                quantity=qty,
                line_total=line.unit_price * qty,
                available=line.available,
                out_of_stock=False,
                image_url=line.image_url,
            )
        )
    return result