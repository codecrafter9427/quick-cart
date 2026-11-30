"""Order and checkout schemas."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class OrderItemOut(BaseModel):
    id: UUID | None = None
    product_id: UUID
    product_name: str
    unit_label: str
    unit_price: Decimal
    quantity: int
    line_total: Decimal
    status: str = "pending"
    fulfilled_quantity: int = 0


class PaymentOut(BaseModel):
    method: str
    status: str
    amount: Decimal
    provider: str
    provider_ref: str | None = None


class OrderOut(BaseModel):
    id: UUID
    user_id: UUID
    store_id: UUID
    address_id: UUID
    status: str
    subtotal: Decimal
    discount_amount: Decimal
    delivery_fee: Decimal
    tax_amount: Decimal
    total: Decimal
    delivery_instructions: str | None = None
    idempotency_key: str | None = None
    placed_at: datetime
    cancelled_at: datetime | None = None
    customer_name: str | None = None
    order_number: str | None = None
    is_gift: bool = False
    gift_recipient_name: str | None = None
    gift_message: str | None = None
    items: list[OrderItemOut] = Field(default_factory=list)
    payment: PaymentOut | None = None


class SubstitutionDecisionBody(BaseModel):
    decision: str = Field(..., pattern="^(accept|reject)$")


class ReorderOut(BaseModel):
    added: int
    skipped: list[str] = Field(default_factory=list)


class OrderCreateBody(BaseModel):
    address_id: UUID
    payment_method: str = Field(..., pattern="^(cod|simulated_online|wallet)$")
    coupon_code: str | None = None
    delivery_instructions: str | None = None
    store_id: UUID | None = None
    slot_start: datetime | None = None
    slot_end: datetime | None = None
    is_gift: bool = False
    gift_recipient_name: str | None = None
    gift_message: str | None = None
    campaign_code: str | None = None
    referral_code: str | None = None


class OrderListResponse(BaseModel):
    items: list[OrderOut]
    page: int
    page_size: int
    total: int