"""Wallet, loyalty, slots, reviews, and saved lists. Balances are sums of entries."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from fastapi import status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.errors import http_error
from app.models import (
    Coupon,
    LoyaltyAccount,
    LoyaltyEntry,
    MembershipPlan,
    Notification,
    NotificationPreference,
    Order,
    OrderItem,
    Product,
    ProductReview,
    ProductView,
    ShoppingList,
    ShoppingListItem,
    SlotTemplate,
    UserMembership,
    WalletAccount,
    WalletEntry,
    WishlistItem,
)
from app.models.enums import OrderStatus
from app.services.pricing import money

POINTS_PER_RUPEE = 1


def _wallet(db: Session, user_id: uuid.UUID) -> WalletAccount:
    account = db.query(WalletAccount).filter(WalletAccount.user_id == user_id).one_or_none()
    if account is None:
        account = WalletAccount(user_id=user_id)
        db.add(account)
        db.flush()
    return account


def wallet_balance(db: Session, account_id: uuid.UUID) -> Decimal:
    total = db.query(func.coalesce(func.sum(WalletEntry.amount), 0)).filter(WalletEntry.account_id == account_id).scalar()
    return money(Decimal(total))


def credit_wallet(db: Session, *, user_id: uuid.UUID, amount: Decimal, entry_type: str, order_id: uuid.UUID | None = None) -> WalletEntry:
    amount = money(Decimal(amount))
    if amount <= 0:
        raise http_error(status.HTTP_400_BAD_REQUEST, "wallet_amount", "Amount must be positive")
    account = _wallet(db, user_id)
    entry = WalletEntry(account_id=account.id, amount=amount, entry_type=entry_type, order_id=order_id)
    db.add(entry)
    return entry


def debit_wallet(db: Session, *, user_id: uuid.UUID, amount: Decimal, entry_type: str, order_id: uuid.UUID | None = None) -> WalletEntry:
    amount = money(Decimal(amount))
    if amount <= 0:
        raise http_error(status.HTTP_400_BAD_REQUEST, "wallet_amount", "Amount must be positive")
    account = db.query(WalletAccount).filter(WalletAccount.user_id == user_id).with_for_update().one_or_none()
    if account is None:
        raise http_error(status.HTTP_400_BAD_REQUEST, "wallet_insufficient", "Wallet balance is too low")
    balance = wallet_balance(db, account.id)
    if balance < amount:
        raise http_error(
            status.HTTP_400_BAD_REQUEST,
            "wallet_insufficient",
            "Wallet balance is too low",
            {"balance": str(balance)},
        )
    entry = WalletEntry(account_id=account.id, amount=-amount, entry_type=entry_type, order_id=order_id)
    db.add(entry)
    db.flush()
    return entry


def membership_discount(db: Session, user_id: uuid.UUID, subtotal: Decimal) -> Decimal:
    row = (
        db.query(MembershipPlan.discount_percent)
        .join(UserMembership, UserMembership.plan_id == MembershipPlan.id)
        .filter(UserMembership.user_id == user_id, UserMembership.is_active.is_(True), MembershipPlan.is_active.is_(True))
        .order_by(MembershipPlan.discount_percent.desc())
        .first()
    )
    if row is None:
        return Decimal("0")
    return money(subtotal * Decimal(row[0]) / Decimal("100"))


def assert_slot_capacity(db: Session, *, store_id: uuid.UUID, slot_start: datetime, slot_end: datetime) -> None:
    template = (
        db.query(SlotTemplate)
        .filter(
            SlotTemplate.store_id == store_id,
            SlotTemplate.slot_start == slot_start,
            SlotTemplate.slot_end == slot_end,
        )
        .one_or_none()
    )
    if template is None:
        raise http_error(status.HTTP_400_BAD_REQUEST, "slot_unavailable", "That delivery slot is not offered")
    used = (
        db.query(Order)
        .filter(
            Order.store_id == store_id,
            Order.slot_start == slot_start,
            Order.status != OrderStatus.CANCELLED.value,
        )
        .count()
    )
    if used >= template.capacity:
        raise http_error(status.HTTP_400_BAD_REQUEST, "slot_full", "That delivery slot is full")


def earn_loyalty(db: Session, order: Order) -> LoyaltyEntry | None:
    if order.status != OrderStatus.DELIVERED.value:
        return None
    existing = db.query(LoyaltyEntry).filter(LoyaltyEntry.order_id == order.id).one_or_none()
    if existing is not None:
        return existing
    account = db.query(LoyaltyAccount).filter(LoyaltyAccount.user_id == order.user_id).one_or_none()
    if account is None:
        account = LoyaltyAccount(user_id=order.user_id)
        db.add(account)
        db.flush()
    from app.models import LoyaltyConfig

    config = db.query(LoyaltyConfig).first()
    rate = config.points_per_rupee if config is not None else POINTS_PER_RUPEE
    points = int(Decimal(order.total)) * rate
    entry = LoyaltyEntry(account_id=account.id, points=points, order_id=order.id, reason="delivered")
    db.add(entry)
    return entry


def loyalty_points(db: Session, user_id: uuid.UUID) -> int:
    account = db.query(LoyaltyAccount).filter(LoyaltyAccount.user_id == user_id).one_or_none()
    if account is None:
        return 0
    total = db.query(func.coalesce(func.sum(LoyaltyEntry.points), 0)).filter(LoyaltyEntry.account_id == account.id).scalar()
    return int(total)


def record_product_view(db: Session, *, user_id: uuid.UUID, product_id: uuid.UUID) -> None:
    db.add(ProductView(user_id=user_id, product_id=product_id))


def add_review(db: Session, *, user_id: uuid.UUID, product_id: uuid.UUID, rating: int, body: str | None) -> ProductReview:
    if rating < 1 or rating > 5:
        raise http_error(status.HTTP_400_BAD_REQUEST, "invalid_rating", "Rating must be from 1 to 5")
    delivered = (
        db.query(Order.id)
        .join(OrderItem, OrderItem.order_id == Order.id)
        .filter(
            Order.user_id == user_id,
            Order.status == OrderStatus.DELIVERED.value,
            OrderItem.product_id == product_id,
        )
        .first()
    )
    if delivered is None:
        raise http_error(status.HTTP_400_BAD_REQUEST, "review_not_allowed", "Review a product only after it is delivered")
    existing = db.query(ProductReview).filter(ProductReview.user_id == user_id, ProductReview.product_id == product_id).one_or_none()
    if existing is not None:
        raise http_error(status.HTTP_409_CONFLICT, "review_exists", "You already reviewed this product")
    review = ProductReview(user_id=user_id, product_id=product_id, order_id=delivered[0], rating=rating, body=body)
    db.add(review)
    return review


def review_average(db: Session, product_id: uuid.UUID) -> dict:
    row = (
        db.query(func.count(ProductReview.id), func.avg(ProductReview.rating))
        .filter(ProductReview.product_id == product_id)
        .one()
    )
    return {"count": int(row[0] or 0), "average": float(row[1]) if row[1] is not None else None}


def qualifying_offers(db: Session, user_id: uuid.UUID) -> list[Coupon]:
    from app.models import CouponRedemption

    redeemed = {
        row[0]
        for row in db.query(CouponRedemption.coupon_id).filter(CouponRedemption.user_id == user_id).all()
    }
    now_coupons = db.query(Coupon).filter(Coupon.is_active.is_(True)).all()
    return [coupon for coupon in now_coupons if coupon.id not in redeemed]
