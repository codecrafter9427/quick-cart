"""Customer address schemas."""

from __future__ import annotations

from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class AddressOut(BaseModel):
    id: UUID
    label: str
    line1: str
    line2: str | None = None
    city: str
    state: str
    postal_code: str
    lat: Decimal | None = None
    lng: Decimal | None = None
    is_default: bool
    is_serviceable: bool


class AddressCreate(BaseModel):
    label: str = Field(..., max_length=64)
    line1: str = Field(..., max_length=255)
    line2: str | None = Field(None, max_length=255)
    city: str = Field(..., max_length=128)
    state: str = Field(..., max_length=128)
    postal_code: str = Field(..., max_length=16)
    lat: Decimal | None = None
    lng: Decimal | None = None
    is_serviceable: bool = True


class AddressPatch(BaseModel):
    label: str | None = Field(None, max_length=64)
    line1: str | None = Field(None, max_length=255)
    line2: str | None = None
    city: str | None = None
    state: str | None = None
    postal_code: str | None = None
    lat: Decimal | None = None
    lng: Decimal | None = None
    is_serviceable: bool | None = None