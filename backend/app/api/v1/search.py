"""Search and suggestions."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.api.v1.catalog import _product_item
from app.dependencies import AuthContext, get_auth_context
from app.db.session import get_db
from app.models import Product
from app.schemas.catalog import PaginatedProducts

router = APIRouter(prefix="/search", tags=["search"])

POPULAR_TERMS = [
    "Milk",
    "Banana",
    "Rice",
    "Paneer",
    "Coffee",
    "Tomato",
    "Chips",
    "Shampoo",
]


@router.get("", response_model=PaginatedProducts)
def search_products(
    db: Session = Depends(get_db),
    _auth: AuthContext = Depends(get_auth_context),
    q: str | None = None,
    category_id: uuid.UUID | None = None,
    brand_id: uuid.UUID | None = None,
    sort: str = Query("name", pattern="^(price_asc|price_desc|name)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> PaginatedProducts:
    query = db.query(Product).filter(Product.is_active.is_(True))
    if category_id is not None:
        query = query.filter(Product.category_id == category_id)
    if brand_id is not None:
        query = query.filter(Product.brand_id == brand_id)
    if q:
        like = f"%{q.strip()}%"
        query = query.filter(or_(Product.name.ilike(like), Product.description.ilike(like)))

    total = query.with_entities(func.count(Product.id)).scalar() or 0
    if sort == "price_asc":
        query = query.order_by(Product.price.asc())
    elif sort == "price_desc":
        query = query.order_by(Product.price.desc())
    else:
        query = query.order_by(Product.name)

    rows = query.offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedProducts(
        items=[_product_item(p) for p in rows],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.get("/suggestions")
def search_suggestions(
    db: Session = Depends(get_db),
    _auth: AuthContext = Depends(get_auth_context),
    q: str = Query(..., min_length=1),
) -> dict:
    prefix = f"{q.strip()}%"
    rows = (
        db.query(Product.name)
        .filter(Product.is_active.is_(True), Product.name.ilike(prefix))
        .order_by(Product.name)
        .limit(10)
        .all()
    )
    return {"suggestions": [r[0] for r in rows]}


@router.get("/popular")
def popular_terms(
    _auth: AuthContext = Depends(get_auth_context),
) -> dict:
    return {"terms": POPULAR_TERMS}