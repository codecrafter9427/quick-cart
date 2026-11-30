"""Admin catalog and inventory (thin M2)."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.dependencies import AuthContext, require_permission, require_role
from app.services.access import INVENTORY_READ, allowed_store_ids
from app.errors import http_error
from app.db.session import get_db
from app.models import Inventory, InventoryMovement, Product, ProductImage
from app.models.enums import UserRole
from app.schemas.catalog import ProductDetail, ProductListItem
from app.services.audit import record_audit
from app.services.inventory import adjust_inventory, available_quantity

router = APIRouter(prefix="/admin", tags=["admin"])


class ProductCreateBody(BaseModel):
    category_id: uuid.UUID
    brand_id: uuid.UUID | None = None
    name: str
    slug: str | None = None
    description: str | None = None
    unit_label: str
    mrp: Decimal
    price: Decimal
    is_trending: bool = False
    image_url: str | None = None


class ProductPatchBody(BaseModel):
    name: str | None = None
    description: str | None = None
    unit_label: str | None = None
    mrp: Decimal | None = None
    price: Decimal | None = None
    is_active: bool | None = None
    is_trending: bool | None = None
    image_url: str | None = None
    category_id: uuid.UUID | None = None
    brand_id: uuid.UUID | None = None


class InventoryRow(BaseModel):
    store_id: uuid.UUID
    product_id: uuid.UUID
    product_name: str
    quantity_on_hand: int
    reserved_quantity: int
    available: int
    reorder_level: int
    is_low_stock: bool


class InventoryMovementRow(BaseModel):
    id: uuid.UUID
    store_id: uuid.UUID
    product_id: uuid.UUID
    product_name: str
    quantity_delta: int
    reason: str
    created_at: datetime


class InventoryAdjustBody(BaseModel):
    store_id: uuid.UUID
    product_id: uuid.UUID
    quantity_delta: int = Field(...)
    reason: str = Field(default="admin_adjust", max_length=128)


@router.post("/products", response_model=ProductListItem, status_code=status.HTTP_201_CREATED)
def admin_create_product(
    body: ProductCreateBody,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_role(UserRole.ADMIN.value)),
) -> ProductListItem:
    slug = body.slug or body.name.lower().replace(" ", "-")
    existing = db.query(Product).filter(Product.slug == slug).one_or_none()
    if existing is not None:
        raise http_error(status.HTTP_409_CONFLICT, "slug_exists", "Product slug already exists")

    discount = Decimal("0")
    if body.mrp > 0:
        discount = ((body.mrp - body.price) / body.mrp * Decimal("100")).quantize(Decimal("0.01"))

    product = Product(
        category_id=body.category_id,
        brand_id=body.brand_id,
        name=body.name.strip(),
        slug=slug,
        description=body.description,
        unit_label=body.unit_label,
        mrp=body.mrp,
        price=body.price,
        discount_percent=discount,
        is_active=True,
        is_trending=body.is_trending,
        image_url=body.image_url,
    )
    db.add(product)
    db.flush()
    record_audit(
        db,
        actor_user_id=auth.user_id,
        action="admin.product.created",
        entity_type="product",
        entity_id=product.id,
    )
    db.commit()
    db.refresh(product)
    return ProductListItem(
        id=product.id,
        name=product.name,
        slug=product.slug,
        unit_label=product.unit_label,
        mrp=product.mrp,
        price=product.price,
        discount_percent=product.discount_percent,
        is_trending=product.is_trending,
        image_url=product.image_url,
        category_id=product.category_id,
        brand_id=product.brand_id,
    )


@router.patch("/products/{product_id}", response_model=ProductListItem)
def admin_patch_product(
    product_id: uuid.UUID,
    body: ProductPatchBody,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_role(UserRole.ADMIN.value)),
) -> ProductListItem:
    product = db.query(Product).filter(Product.id == product_id).one_or_none()
    if product is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "product_not_found", "Product not found")

    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(product, field, value)

    if body.mrp is not None or body.price is not None:
        mrp = product.mrp
        price = product.price
        if mrp > 0:
            product.discount_percent = ((mrp - price) / mrp * Decimal("100")).quantize(Decimal("0.01"))

    record_audit(
        db,
        actor_user_id=auth.user_id,
        action="admin.product.updated",
        entity_type="product",
        entity_id=product.id,
    )
    db.commit()
    db.refresh(product)
    return ProductListItem(
        id=product.id,
        name=product.name,
        slug=product.slug,
        unit_label=product.unit_label,
        mrp=product.mrp,
        price=product.price,
        discount_percent=product.discount_percent,
        is_trending=product.is_trending,
        image_url=product.image_url,
        category_id=product.category_id,
        brand_id=product.brand_id,
    )


def _inventory_row(inv: Inventory, product: Product) -> InventoryRow:
    on_hand = inv.quantity_on_hand
    return InventoryRow(
        store_id=inv.store_id,
        product_id=inv.product_id,
        product_name=product.name,
        quantity_on_hand=on_hand,
        reserved_quantity=inv.reserved_quantity,
        available=available_quantity(inv),
        reorder_level=inv.reorder_level,
        is_low_stock=on_hand <= inv.reorder_level,
    )


@router.get("/inventory", response_model=list[InventoryRow])
def admin_list_inventory(
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_permission(INVENTORY_READ)),
    store_id: uuid.UUID | None = None,
    low_stock: bool = False,
) -> list[InventoryRow]:
    query = db.query(Inventory, Product).join(Product, Product.id == Inventory.product_id)
    allowed = allowed_store_ids(db, user_id=auth.user_id, role=auth.role)
    if allowed is not None:
        if not allowed:
            return []
        query = query.filter(Inventory.store_id.in_(allowed))
    if store_id is not None:
        if allowed is not None and store_id not in allowed:
            raise http_error(status.HTTP_403_FORBIDDEN, "forbidden", "Store is outside your access")
        query = query.filter(Inventory.store_id == store_id)
    rows = query.order_by(Product.name).limit(500).all()
    items = [_inventory_row(inv, product) for inv, product in rows]
    if low_stock:
        items = [row for row in items if row.is_low_stock]
    return items


@router.get("/inventory/movements", response_model=list[InventoryMovementRow])
def admin_list_movements(
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_role(UserRole.ADMIN.value)),
    store_id: uuid.UUID | None = None,
    product_id: uuid.UUID | None = None,
    limit: int = Query(50, ge=1, le=200),
) -> list[InventoryMovementRow]:
    query = db.query(InventoryMovement, Product).join(Product, Product.id == InventoryMovement.product_id)
    if store_id is not None:
        query = query.filter(InventoryMovement.store_id == store_id)
    if product_id is not None:
        query = query.filter(InventoryMovement.product_id == product_id)
    rows = query.order_by(InventoryMovement.created_at.desc()).limit(limit).all()
    return [
        InventoryMovementRow(
            id=movement.id,
            store_id=movement.store_id,
            product_id=movement.product_id,
            product_name=product.name,
            quantity_delta=movement.quantity_delta,
            reason=movement.reason,
            created_at=movement.created_at,
        )
        for movement, product in rows
    ]


@router.post("/inventory/adjust", response_model=InventoryRow)
def admin_adjust(
    body: InventoryAdjustBody,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_role(UserRole.ADMIN.value)),
) -> InventoryRow:
    try:
        inv = adjust_inventory(
            db,
            store_id=body.store_id,
            product_id=body.product_id,
            quantity_delta=body.quantity_delta,
            reason=body.reason,
            actor_user_id=auth.user_id,
        )
    except ValueError:
        raise http_error(status.HTTP_400_BAD_REQUEST, "insufficient_stock", "Adjustment would make stock negative") from None

    product = db.query(Product).filter(Product.id == body.product_id).one()
    record_audit(
        db,
        actor_user_id=auth.user_id,
        action="admin.inventory.adjusted",
        entity_type="inventory",
        entity_id=inv.id,
        details={"quantity_delta": body.quantity_delta, "product_id": str(body.product_id)},
    )
    db.commit()
    db.refresh(inv)
    return _inventory_row(inv, product)