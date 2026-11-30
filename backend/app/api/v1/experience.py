"""Customer lists, wallet, loyalty, reviews, slots, and notification preferences."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies import AuthContext, get_auth_context, require_role
from app.errors import http_error
from app.models import (
    Coupon,
    Notification,
    NotificationPreference,
    Product,
    ShoppingList,
    ShoppingListItem,
    SlotTemplate,
    UserMembership,
    WishlistItem,
)
from app.models.enums import UserRole
from app.services.experience import (
    add_review,
    credit_wallet,
    loyalty_points,
    qualifying_offers,
    review_average,
    wallet_balance,
)
from app.services.experience import _wallet
from fastapi import status

router = APIRouter(tags=["experience"])


class ProductBody(BaseModel):
    product_id: uuid.UUID
    quantity: int = 1


class ListBody(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)


class ReviewBody(BaseModel):
    rating: int
    body: str | None = None


class PreferenceBody(BaseModel):
    channel: str
    enabled: bool


class CreditBody(BaseModel):
    amount: str
    user_id: uuid.UUID


def _customer(auth: AuthContext = Depends(require_role(UserRole.CUSTOMER.value))) -> AuthContext:
    return auth


@router.get("/me/wishlist")
def list_wishlist(db: Session = Depends(get_db), auth: AuthContext = Depends(_customer)) -> dict:
    rows = db.query(WishlistItem).filter(WishlistItem.user_id == auth.user_id).all()
    return {"items": [str(row.product_id) for row in rows]}


@router.post("/me/wishlist")
def add_wishlist(body: ProductBody, db: Session = Depends(get_db), auth: AuthContext = Depends(_customer)) -> dict:
    exists = db.query(WishlistItem).filter(WishlistItem.user_id == auth.user_id, WishlistItem.product_id == body.product_id).one_or_none()
    if exists is None:
        db.add(WishlistItem(user_id=auth.user_id, product_id=body.product_id))
        db.commit()
    return list_wishlist(db, auth)


@router.delete("/me/wishlist/{product_id}")
def remove_wishlist(product_id: uuid.UUID, db: Session = Depends(get_db), auth: AuthContext = Depends(_customer)) -> dict:
    db.query(WishlistItem).filter(WishlistItem.user_id == auth.user_id, WishlistItem.product_id == product_id).delete()
    db.commit()
    return list_wishlist(db, auth)


@router.post("/me/lists")
def create_list(body: ListBody, db: Session = Depends(get_db), auth: AuthContext = Depends(_customer)) -> dict:
    row = ShoppingList(user_id=auth.user_id, name=body.name)
    db.add(row)
    db.commit()
    return {"id": str(row.id), "name": row.name}


@router.post("/me/lists/{list_id}/items")
def add_list_item(list_id: uuid.UUID, body: ProductBody, db: Session = Depends(get_db), auth: AuthContext = Depends(_customer)) -> dict:
    owned = db.query(ShoppingList).filter(ShoppingList.id == list_id, ShoppingList.user_id == auth.user_id).one_or_none()
    if owned is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "list_not_found", "List not found")
    db.add(ShoppingListItem(list_id=list_id, product_id=body.product_id, quantity=body.quantity))
    db.commit()
    return {"list_id": str(list_id), "product_id": str(body.product_id)}


@router.get("/me/recently-viewed")
def recently_viewed(db: Session = Depends(get_db), auth: AuthContext = Depends(_customer)) -> dict:
    from app.models import ProductView

    rows = (
        db.query(ProductView)
        .filter(ProductView.user_id == auth.user_id)
        .order_by(ProductView.viewed_at.desc())
        .limit(20)
        .all()
    )
    return {"items": [str(row.product_id) for row in rows]}


@router.get("/me/wallet")
def my_wallet(db: Session = Depends(get_db), auth: AuthContext = Depends(_customer)) -> dict:
    account = _wallet(db, auth.user_id)
    db.commit()
    return {"balance": str(wallet_balance(db, account.id))}


@router.post("/admin/wallets/credit")
def admin_credit_wallet(
    body: CreditBody,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_role(UserRole.ADMIN.value)),
) -> dict:
    from decimal import Decimal

    credit_wallet(db, user_id=body.user_id, amount=Decimal(body.amount), entry_type="credit")
    db.commit()
    account = _wallet(db, body.user_id)
    return {"balance": str(wallet_balance(db, account.id))}


@router.get("/me/loyalty")
def my_loyalty(db: Session = Depends(get_db), auth: AuthContext = Depends(_customer)) -> dict:
    return {"points": loyalty_points(db, auth.user_id)}


@router.get("/me/offers")
def my_offers(db: Session = Depends(get_db), auth: AuthContext = Depends(_customer)) -> dict:
    offers = qualifying_offers(db, auth.user_id)
    return {"items": [{"code": offer.code, "discount_type": offer.discount_type, "discount_value": str(offer.discount_value)} for offer in offers]}


@router.get("/memberships")
def list_plans(db: Session = Depends(get_db), auth: AuthContext = Depends(get_auth_context)) -> dict:
    from app.models import MembershipPlan

    rows = db.query(MembershipPlan).filter(MembershipPlan.is_active.is_(True)).all()
    return {"items": [{"id": str(row.id), "name": row.name, "discount_percent": str(row.discount_percent)} for row in rows]}


@router.post("/me/memberships/{plan_id}")
def join_plan(plan_id: uuid.UUID, db: Session = Depends(get_db), auth: AuthContext = Depends(_customer)) -> dict:
    from app.models import MembershipPlan

    plan = db.query(MembershipPlan).filter(MembershipPlan.id == plan_id, MembershipPlan.is_active.is_(True)).one_or_none()
    if plan is None:
        raise http_error(status.HTTP_404_NOT_FOUND, "plan_not_found", "Membership plan not found")
    db.add(UserMembership(user_id=auth.user_id, plan_id=plan.id, is_active=True))
    db.commit()
    return {"plan_id": str(plan.id), "discount_percent": str(plan.discount_percent)}


@router.get("/stores/{store_id}/slots")
def store_slots(store_id: uuid.UUID, db: Session = Depends(get_db), auth: AuthContext = Depends(get_auth_context)) -> dict:
    rows = db.query(SlotTemplate).filter(SlotTemplate.store_id == store_id).all()
    return {
        "items": [
            {
                "id": str(row.id),
                "label": row.label,
                "slot_start": row.slot_start.isoformat(),
                "slot_end": row.slot_end.isoformat(),
                "capacity": row.capacity,
            }
            for row in rows
        ]
    }


@router.post("/products/{product_id}/reviews")
def create_review(
    product_id: uuid.UUID,
    body: ReviewBody,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(_customer),
) -> dict:
    review = add_review(db, user_id=auth.user_id, product_id=product_id, rating=body.rating, body=body.body)
    db.commit()
    return {"id": str(review.id), "average": review_average(db, product_id)}


@router.get("/products/{product_id}/reviews")
def list_reviews(product_id: uuid.UUID, db: Session = Depends(get_db), auth: AuthContext = Depends(get_auth_context)) -> dict:
    return review_average(db, product_id)


@router.get("/me/notifications")
def my_notifications(db: Session = Depends(get_db), auth: AuthContext = Depends(_customer)) -> dict:
    rows = db.query(Notification).filter(Notification.user_id == auth.user_id).order_by(Notification.created_at.desc()).limit(50).all()
    return {"items": [{"id": str(row.id), "title": row.title, "body": row.body, "is_read": row.is_read} for row in rows]}


@router.post("/me/notification-preferences")
def set_preference(body: PreferenceBody, db: Session = Depends(get_db), auth: AuthContext = Depends(_customer)) -> dict:
    row = (
        db.query(NotificationPreference)
        .filter(NotificationPreference.user_id == auth.user_id, NotificationPreference.channel == body.channel)
        .one_or_none()
    )
    if row is None:
        row = NotificationPreference(user_id=auth.user_id, channel=body.channel, enabled=body.enabled)
        db.add(row)
    else:
        row.enabled = body.enabled
    db.commit()
    return {"channel": row.channel, "enabled": row.enabled}
