"""Cart and checkout pricing — server-side totals, coupons, tax, delivery."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.errors import http_error
from app.models import Coupon, CouponRedemption
from app.models.enums import CouponDiscountType
from fastapi import status


def money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class PricingBreakdown:
    subtotal: Decimal
    discount_amount: Decimal
    delivery_fee: Decimal
    tax_amount: Decimal
    total: Decimal
    min_order_met: bool
    coupon_code: str | None
    coupon_id: str | None


def delivery_fee_for_subtotal(subtotal: Decimal, settings: Settings | None = None) -> Decimal:
    s = settings or get_settings()
    if subtotal < s.free_delivery_threshold:
        return money(s.delivery_fee)
    return Decimal("0")


def tax_amount(subtotal: Decimal, discount: Decimal, settings: Settings | None = None) -> Decimal:
    s = settings or get_settings()
    base = subtotal - discount
    if base < 0:
        base = Decimal("0")
    return money(base * s.tax_rate)


def validate_coupon(
    db: Session,
    code: str,
    subtotal: Decimal,
    *,
    raise_on_invalid: bool = True,
) -> tuple[Coupon | None, Decimal]:
    """Return (coupon, discount_amount). Discount 0 if code empty."""
    normalized = code.strip().upper()
    if not normalized:
        return None, Decimal("0")

    coupon = db.query(Coupon).filter(Coupon.code == normalized).one_or_none()
    now = datetime.now(timezone.utc)

    def fail(code_err: str, message: str) -> tuple[Coupon | None, Decimal]:
        if raise_on_invalid:
            raise http_error(status.HTTP_400_BAD_REQUEST, code_err, message)
        return None, Decimal("0")

    if coupon is None or not coupon.is_active:
        return fail("invalid_coupon", "Coupon code is not valid")

    if coupon.starts_at > now or coupon.ends_at < now:
        return fail("coupon_expired", "Coupon is outside its valid date range")

    if subtotal < coupon.min_order_amount:
        if raise_on_invalid:
            raise http_error(
                status.HTTP_400_BAD_REQUEST,
                "coupon_min_order",
                f"Order subtotal must be at least {coupon.min_order_amount} for this coupon",
                {"min_order_amount": str(coupon.min_order_amount)},
            )
        return None, Decimal("0")

    discount = Decimal("0")
    if coupon.discount_type == CouponDiscountType.PERCENT.value:
        discount = money(subtotal * coupon.discount_value / Decimal("100"))
        if coupon.max_discount is not None and discount > coupon.max_discount:
            discount = money(coupon.max_discount)
    elif coupon.discount_type == CouponDiscountType.FIXED.value:
        discount = money(min(coupon.discount_value, subtotal))
    else:
        return fail("invalid_coupon", "Unknown coupon discount type")

    if discount < 0:
        discount = Decimal("0")

    if coupon.usage_limit is not None:
        used = (
            db.query(func.count(CouponRedemption.id))
            .filter(CouponRedemption.coupon_id == coupon.id)
            .scalar()
            or 0
        )
        if int(used) >= coupon.usage_limit:
            return fail("coupon_usage_limit", "Coupon usage limit has been reached")

    return coupon, discount


def lock_coupon_for_redemption(db: Session, coupon: Coupon) -> Coupon:
    """Re-check usage_limit under a row lock. Call inside the order transaction."""
    locked = db.query(Coupon).filter(Coupon.id == coupon.id).with_for_update().one()
    if locked.usage_limit is None:
        return locked
    used = (
        db.query(func.count(CouponRedemption.id))
        .filter(CouponRedemption.coupon_id == locked.id)
        .scalar()
        or 0
    )
    if int(used) >= locked.usage_limit:
        raise http_error(
            status.HTTP_400_BAD_REQUEST,
            "coupon_usage_limit",
            "Coupon usage limit has been reached",
        )
    return locked


FULFILLED_LINE_STATUSES = frozenset({"picked", "substitution_accepted"})


def fulfilled_merchandise(items) -> Decimal:
    """Charged goods are picked lines and accepted substitutions. Short lines contribute nothing."""
    total = Decimal("0")
    for item in items:
        if item.status in FULFILLED_LINE_STATUSES:
            total += Decimal(item.unit_price) * int(item.fulfilled_quantity)
    return money(total)


def apply_fulfilled_totals(order) -> Decimal:
    """Reprice an order from fulfilled lines. Returns how much a captured payment should shrink."""
    previous = money(Decimal(order.total))
    subtotal = fulfilled_merchandise(order.items)
    discount = min(money(Decimal(order.discount_amount)), subtotal)
    breakdown = compute_breakdown(subtotal, discount)
    order.subtotal = breakdown.subtotal
    order.discount_amount = breakdown.discount_amount
    order.delivery_fee = breakdown.delivery_fee
    order.tax_amount = breakdown.tax_amount
    order.total = breakdown.total
    shrink = money(previous - order.total)
    return shrink if shrink > 0 else Decimal("0")


def compute_breakdown(
    subtotal: Decimal,
    discount_amount: Decimal,
    *,
    settings: Settings | None = None,
    coupon_code: str | None = None,
    coupon_id: str | None = None,
) -> PricingBreakdown:
    s = settings or get_settings()
    delivery = delivery_fee_for_subtotal(subtotal, s)
    tax = tax_amount(subtotal, discount_amount, s)
    total = money(subtotal - discount_amount + delivery + tax)
    min_met = subtotal >= s.min_order_amount
    return PricingBreakdown(
        subtotal=money(subtotal),
        discount_amount=money(discount_amount),
        delivery_fee=delivery,
        tax_amount=tax,
        total=total,
        min_order_met=min_met,
        coupon_code=coupon_code,
        coupon_id=coupon_id,
    )