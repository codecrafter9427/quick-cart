"""Delivery and admin ops schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class OrderStatusBody(BaseModel):
    status: str


class AssignPartnerBody(BaseModel):
    partner_id: uuid.UUID


class AvailabilityBody(BaseModel):
    is_available: bool


class PartnerStatusBody(BaseModel):
    status: str = Field(..., description="picked_up | out_for_delivery | delivered")
    lat: Decimal | None = None
    lng: Decimal | None = None
    note: str | None = None


class TrackingEventOut(BaseModel):
    id: uuid.UUID
    status: str
    lat: Decimal | None
    lng: Decimal | None
    note: str | None
    is_simulated: bool
    created_at: datetime


class OrderTrackingOut(BaseModel):
    order_id: uuid.UUID
    order_status: str
    assignment_id: uuid.UUID | None
    is_simulated: bool
    events: list[TrackingEventOut]


class PartnerListItem(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    display_name: str
    email: str
    vehicle_type: str
    is_available: bool
    rating: Decimal
    total_deliveries: int
    active_assignments: int


class PartnerListResponse(BaseModel):
    items: list[PartnerListItem]


class AssignmentAddressOut(BaseModel):
    line1: str
    line2: str | None
    city: str
    lat: Decimal | None
    lng: Decimal | None


class AssignmentItemSummary(BaseModel):
    product_name: str
    quantity: int
    unit_label: str


class AssignmentOrderOut(BaseModel):
    id: uuid.UUID
    status: str
    total: Decimal
    delivery_instructions: str | None
    items: list[AssignmentItemSummary]
    address: AssignmentAddressOut
    maps_geo_intent_url: str | None


class AssignmentDetailOut(BaseModel):
    id: uuid.UUID
    status: str
    offered_at: datetime
    accepted_at: datetime | None
    completed_at: datetime | None
    order: AssignmentOrderOut


class AssignmentListResponse(BaseModel):
    items: list[AssignmentDetailOut]


class AdminDeliveryRow(BaseModel):
    id: uuid.UUID
    status: str
    order_id: uuid.UUID
    partner_id: uuid.UUID
    offered_at: datetime
    accepted_at: datetime | None
    completed_at: datetime | None


class AdminDeliveryListResponse(BaseModel):
    items: list[AdminDeliveryRow]


class PartnerMeOut(BaseModel):
    user_id: uuid.UUID
    email: str
    display_name: str
    vehicle_type: str
    is_available: bool
    rating: Decimal
    total_deliveries: int
    earnings_summary: dict


class EarningsOut(BaseModel):
    completed_deliveries: int
    fee_per_delivery_inr: str
    total_earnings_inr: str
    note: str