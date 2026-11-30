"""Catalog and home feeds."""

from __future__ import annotations

import uuid
from decimal import Decimal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.dependencies import AuthContext, get_auth_context
from app.errors import http_error
from app.db.session import get_db
from app.models import Category, Brand, Product, ProductImage, Store, Order, OrderItem, Inventory
from app.models.enums import OrderStatus, UserRole
from app.schemas.catalog import (
    BannerOut,
    BrandOut,
    CategoryOut,
    HomeResponse,
    PaginatedProducts,
    ProductDetail,
    ProductImageOut,
    ProductListItem,
    StoreOut,
)
from app.services.inventory import available_quantity

router = APIRouter(tags=["catalog"])


def _product_item(p: Product) -> ProductListItem:
    return ProductListItem(
        id=p.id,
        name=p.name,
        slug=p.slug,
        unit_label=p.unit_label,
        mrp=p.mrp,
        price=p.price,
        discount_percent=p.discount_percent,
        is_trending=p.is_trending,
        image_url=p.image_url,
        category_id=p.category_id,
        brand_id=p.brand_id,
    )


@router.get("/stores", response_model=list[StoreOut])
def list_stores(
    db: Session = Depends(get_db),
    _auth: AuthContext = Depends(get_auth_context),
) -> list[StoreOut]:
    rows = db.query(Store).filter(Store.is_active.is_(True)).order_by(Store.name).all()
    return [StoreOut.model_validate(s, from_attributes=True) for s in rows]


@router.get("/stores/{store_id}", response_model=StoreOut)
def get_store(
    store_id: uuid.UUID,
    db: Session = Depends(get_db),
    _auth: AuthContext = Depends(get_auth_context),
) -> StoreOut:
    store = db.query(Store).filter(Store.id == store_id, Store.is_active.is_(True)).one_or_none()
    if store is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "store_not_found", "Store not found")
    return StoreOut.model_validate(store, from_attributes=True)


@router.get("/categories", response_model=list[CategoryOut])
def list_categories(
    db: Session = Depends(get_db),
    _auth: AuthContext = Depends(get_auth_context),
) -> list[CategoryOut]:
    rows = (
        db.query(Category)
        .filter(Category.is_active.is_(True))
        .order_by(Category.sort_order, Category.name)
        .all()
    )
    return [CategoryOut.model_validate(c, from_attributes=True) for c in rows]


@router.get("/brands", response_model=list[BrandOut])
def list_brands(
    db: Session = Depends(get_db),
    _auth: AuthContext = Depends(get_auth_context),
) -> list[BrandOut]:
    rows = db.query(Brand).order_by(Brand.name).all()
    return [BrandOut.model_validate(b, from_attributes=True) for b in rows]


@router.get("/products", response_model=PaginatedProducts)
def list_products(
    db: Session = Depends(get_db),
    _auth: AuthContext = Depends(get_auth_context),
    category_id: uuid.UUID | None = None,
    brand_id: uuid.UUID | None = None,
    q: str | None = None,
    trending: bool | None = None,
    sort: str = Query("name", pattern="^(price_asc|price_desc|name)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> PaginatedProducts:
    query = db.query(Product).filter(Product.is_active.is_(True))
    if category_id is not None:
        query = query.filter(Product.category_id == category_id)
    if brand_id is not None:
        query = query.filter(Product.brand_id == brand_id)
    if trending is not None:
        query = query.filter(Product.is_trending.is_(trending))
    if q:
        like = f"%{q.strip()}%"
        query = query.filter(or_(Product.name.ilike(like), Product.description.ilike(like)))

    total = query.with_entities(func.count(Product.id)).scalar() or 0
    if sort == "price_asc":
        query = query.order_by(Product.price.asc(), Product.name)
    elif sort == "price_desc":
        query = query.order_by(Product.price.desc(), Product.name)
    else:
        query = query.order_by(Product.name)

    rows = query.offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedProducts(
        items=[_product_item(p) for p in rows],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.get("/products/{product_id}", response_model=ProductDetail)
def get_product(
    product_id: uuid.UUID,
    db: Session = Depends(get_db),
    _auth: AuthContext = Depends(get_auth_context),
) -> ProductDetail:
    product = db.query(Product).filter(Product.id == product_id, Product.is_active.is_(True)).one_or_none()
    if product is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "product_not_found", "Product not found")

    store = db.query(Store).filter(Store.is_active.is_(True)).order_by(Store.created_at).first()
    avail = 0
    if store is not None:
        inv = (
            db.query(Inventory)
            .filter(Inventory.store_id == store.id, Inventory.product_id == product.id)
            .one_or_none()
        )
        if inv is not None:
            avail = available_quantity(inv)

    images = (
        db.query(ProductImage)
        .filter(ProductImage.product_id == product.id)
        .order_by(ProductImage.sort_order)
        .all()
    )
    related = (
        db.query(Product)
        .filter(
            Product.category_id == product.category_id,
            Product.id != product.id,
            Product.is_active.is_(True),
        )
        .order_by(Product.is_trending.desc(), Product.name)
        .limit(6)
        .all()
    )

    base = _product_item(product)
    return ProductDetail(
        **base.model_dump(),
        description=product.description,
        images=[ProductImageOut(url=i.url, sort_order=i.sort_order) for i in images],
        related=[_product_item(r) for r in related],
        available_quantity=avail,
    )


DEMO_BANNERS = [
    BannerOut(title="15-Min Delivery", subtitle="Koramangala dark store", image_url="https://picsum.photos/seed/qc-banner1/800/320"),
    BannerOut(title="Fresh Produce", subtitle="Farm to basket daily", image_url="https://picsum.photos/seed/qc-banner2/800/320"),
]


@router.get("/home", response_model=HomeResponse)
def home(
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(get_auth_context),
) -> HomeResponse:
    store = db.query(Store).filter(Store.is_active.is_(True)).order_by(Store.created_at).first()
    categories = (
        db.query(Category)
        .filter(Category.is_active.is_(True))
        .order_by(Category.sort_order)
        .limit(12)
        .all()
    )
    trending = (
        db.query(Product)
        .filter(Product.is_active.is_(True), Product.is_trending.is_(True))
        .order_by(Product.name)
        .limit(12)
        .all()
    )
    offers = (
        db.query(Product)
        .filter(Product.is_active.is_(True), Product.discount_percent > Decimal("0"))
        .order_by(Product.discount_percent.desc())
        .limit(12)
        .all()
    )

    freq: list[Product] = []
    if auth.role == UserRole.CUSTOMER.value:
        subq = (
            db.query(OrderItem.product_id, func.sum(OrderItem.quantity).label("qty"))
            .join(Order, Order.id == OrderItem.order_id)
            .filter(Order.user_id == auth.user_id, Order.status == OrderStatus.DELIVERED.value)
            .group_by(OrderItem.product_id)
            .order_by(func.sum(OrderItem.quantity).desc())
            .limit(8)
        )
        ids = [row.product_id for row in subq]
        if ids:
            by_id = {p.id: p for p in db.query(Product).filter(Product.id.in_(ids)).all()}
            freq = [by_id[i] for i in ids if i in by_id]

    if not freq:
        freq = trending[:8]

    return HomeResponse(
        store=StoreOut.model_validate(store, from_attributes=True) if store else None,
        categories=[CategoryOut.model_validate(c, from_attributes=True) for c in categories],
        banners=DEMO_BANNERS,
        trending=[_product_item(p) for p in trending],
        special_offers=[_product_item(p) for p in offers],
        frequently_purchased=[_product_item(p) for p in freq],
    )