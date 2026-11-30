"""Shopping cart."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.dependencies import AuthContext, get_auth_context, require_role
from app.errors import http_error
from app.db.session import get_db
from app.models.enums import UserRole
from app.schemas.cart import CartItemOut, CartItemUpsert, CartResponse, CartTotals, CouponApplyBody
from app.services.cart import build_cart_snapshot, clear_cart, get_or_create_cart, upsert_cart_item

router = APIRouter(prefix="/cart", tags=["cart"])


def _cart_response(snapshot) -> CartResponse:
    b = snapshot.breakdown
    return CartResponse(
        cart_id=snapshot.cart_id,
        store_id=snapshot.store_id,
        items=[
            CartItemOut(
                product_id=ln.product_id,
                product_name=ln.product_name,
                unit_label=ln.unit_label,
                unit_price=ln.unit_price,
                quantity=ln.quantity,
                line_total=ln.line_total,
                available=ln.available,
                out_of_stock=ln.out_of_stock,
                image_url=ln.image_url,
            )
            for ln in snapshot.items
        ],
        warnings=snapshot.warnings,
        totals=CartTotals(
            subtotal=b.subtotal,
            discount_amount=b.discount_amount,
            delivery_fee=b.delivery_fee,
            tax_amount=b.tax_amount,
            total=b.total,
            min_order_met=b.min_order_met,
            coupon_code=b.coupon_code,
        ),
    )


@router.get("", response_model=CartResponse)
def get_cart(
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_role(UserRole.CUSTOMER.value)),
    coupon: str | None = Query(None),
) -> CartResponse:
    cart = get_or_create_cart(db, auth.user_id)
    db.commit()
    snapshot = build_cart_snapshot(db, cart, coupon_code=coupon)
    return _cart_response(snapshot)


@router.put("/items", response_model=CartResponse)
def upsert_item(
    body: CartItemUpsert,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_role(UserRole.CUSTOMER.value)),
    coupon: str | None = Query(None),
) -> CartResponse:
    cart = get_or_create_cart(db, auth.user_id)
    try:
        upsert_cart_item(db, cart, body.product_id, body.quantity)
    except ValueError as exc:
        if str(exc) == "product_not_found":
            raise http_error(status.HTTP_404_NOT_FOUND, "product_not_found", "Product not found") from exc
        raise
    db.commit()
    snapshot = build_cart_snapshot(db, cart, coupon_code=coupon)
    return _cart_response(snapshot)


@router.delete("/items/{product_id}", response_model=CartResponse)
def remove_item(
    product_id: uuid.UUID,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_role(UserRole.CUSTOMER.value)),
    coupon: str | None = Query(None),
) -> CartResponse:
    cart = get_or_create_cart(db, auth.user_id)
    upsert_cart_item(db, cart, product_id, 0)
    db.commit()
    snapshot = build_cart_snapshot(db, cart, coupon_code=coupon)
    return _cart_response(snapshot)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def clear_cart_endpoint(
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_role(UserRole.CUSTOMER.value)),
) -> None:
    cart = get_or_create_cart(db, auth.user_id)
    clear_cart(db, cart)
    db.commit()


@router.post("/coupon", response_model=CartResponse)
def apply_coupon_preview(
    body: CouponApplyBody,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_role(UserRole.CUSTOMER.value)),
) -> CartResponse:
    cart = get_or_create_cart(db, auth.user_id)
    snapshot = build_cart_snapshot(db, cart, coupon_code=body.code)
    return _cart_response(snapshot)