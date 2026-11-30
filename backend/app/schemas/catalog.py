"""Catalog and search response schemas."""

from __future__ import annotations

from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class StoreOut(BaseModel):
    id: UUID
    name: str
    code: str
    address_text: str
    lat: Decimal
    lng: Decimal
    is_active: bool
    is_open: bool = True
    delivery_eta_minutes: int


class CategoryOut(BaseModel):
    id: UUID
    name: str
    slug: str
    sort_order: int
    image_url: str | None = None


class BrandOut(BaseModel):
    id: UUID
    name: str
    slug: str


class ProductListItem(BaseModel):
    id: UUID
    name: str
    slug: str
    unit_label: str
    mrp: Decimal
    price: Decimal
    discount_percent: Decimal
    is_trending: bool
    image_url: str | None = None
    category_id: UUID
    brand_id: UUID | None = None
    available_quantity: int = 0


class ProductImageOut(BaseModel):
    url: str
    sort_order: int


class ProductDetail(ProductListItem):
    description: str | None = None
    images: list[ProductImageOut] = Field(default_factory=list)
    related: list[ProductListItem] = Field(default_factory=list)
    available_quantity: int = 0


class PaginatedProducts(BaseModel):
    items: list[ProductListItem]
    page: int
    page_size: int
    total: int


class BannerOut(BaseModel):
    title: str
    subtitle: str
    image_url: str


class HomeResponse(BaseModel):
    store: StoreOut | None
    categories: list[CategoryOut]
    banners: list[BannerOut]
    trending: list[ProductListItem]
    special_offers: list[ProductListItem]
    frequently_purchased: list[ProductListItem]