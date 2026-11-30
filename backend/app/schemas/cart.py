"""Cart and coupon preview schemas."""

from __future__ import annotations

from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class CartItemOut(BaseModel):
    product_id: UUID
    product_name: str
    unit_label: str
    unit_price: Decimal
    quantity: int
    line_total: Decimal
    available: int
    out_of_stock: bool
    image_url: str | None = None


class CartTotals(BaseModel):
    subtotal: Decimal
    discount_amount: Decimal
    delivery_fee: Decimal
    tax_amount: Decimal
    total: Decimal
    min_order_met: bool
    coupon_code: str | None = None


class CartResponse(BaseModel):
    cart_id: UUID
    store_id: UUID
    items: list[CartItemOut]
    warnings: list[str]
    totals: CartTotals


class CartItemUpsert(BaseModel):
    product_id: UUID
    quantity: int = Field(..., ge=0)


class CouponApplyBody(BaseModel):
    code: str


class CouponValidateBody(BaseModel):
    code: str
    subtotal: Decimal | None = None


class CouponValidateResponse(BaseModel):
    valid: bool
    code: str | None = None
    discount_amount: Decimal
    message: str | None = None