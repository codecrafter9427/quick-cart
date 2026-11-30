"""Campaign and referral discounts. Redemptions are locked inside order create."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.errors import http_error
from app.models import Campaign, CampaignRedemption, Product, ReferralCode, ReferralRedemption
from app.models.enums import CouponDiscountType
from app.services.pricing import money


def _discount(kind: str, value: Decimal, subtotal: Decimal) -> Decimal:
    if kind == CouponDiscountType.PERCENT.value:
        return money(subtotal * value / Decimal("100"))
    if kind == CouponDiscountType.FIXED.value:
        return money(min(value, subtotal))
    raise http_error(status.HTTP_400_BAD_REQUEST, "invalid_campaign", "Unknown discount type")


def campaign_discount(
    db: Session,
    *,
    code: str,
    user_id: uuid.UUID,
    subtotal: Decimal,
    product_ids: list[uuid.UUID],
) -> tuple[Campaign, Decimal]:
    campaign = db.query(Campaign).filter(Campaign.code == code.strip().upper()).with_for_update().one_or_none()
    now = datetime.now(timezone.utc)
    if campaign is None or not campaign.is_active:
        raise http_error(status.HTTP_400_BAD_REQUEST, "invalid_campaign", "Campaign code is not valid")
    if campaign.starts_at > now or campaign.ends_at < now:
        raise http_error(status.HTTP_400_BAD_REQUEST, "campaign_expired", "Campaign is outside its valid date range")
    if subtotal < campaign.min_order_amount:
        raise http_error(status.HTTP_400_BAD_REQUEST, "campaign_min_order", "Order is below the campaign minimum")
    if campaign.scope_type == "category" and campaign.scope_id is not None:
        matched = (
            db.query(Product.id)
            .filter(Product.id.in_(product_ids), Product.category_id == campaign.scope_id)
            .first()
        )
        if matched is None:
            raise http_error(status.HTTP_400_BAD_REQUEST, "campaign_scope", "No item in the cart is in this campaign")
    if campaign.scope_type == "product" and campaign.scope_id is not None and campaign.scope_id not in product_ids:
        raise http_error(status.HTTP_400_BAD_REQUEST, "campaign_scope", "The campaign product is not in the cart")
    if campaign.usage_limit is not None:
        used = db.query(func.count(CampaignRedemption.id)).filter(CampaignRedemption.campaign_id == campaign.id).scalar() or 0
        if int(used) >= campaign.usage_limit:
            raise http_error(status.HTTP_400_BAD_REQUEST, "campaign_usage_limit", "Campaign usage limit has been reached")
    mine = (
        db.query(func.count(CampaignRedemption.id))
        .filter(CampaignRedemption.campaign_id == campaign.id, CampaignRedemption.user_id == user_id)
        .scalar()
        or 0
    )
    if int(mine) >= campaign.per_customer_limit:
        raise http_error(status.HTTP_400_BAD_REQUEST, "campaign_customer_limit", "You have already used this campaign")
    return campaign, _discount(campaign.discount_type, campaign.discount_value, subtotal)


def referral_discount(db: Session, *, code: str, user_id: uuid.UUID, subtotal: Decimal) -> tuple[ReferralCode, Decimal]:
    referral = db.query(ReferralCode).filter(ReferralCode.code == code.strip().upper()).with_for_update().one_or_none()
    if referral is None:
        raise http_error(status.HTTP_400_BAD_REQUEST, "invalid_referral", "Referral code is not valid")
    if referral.owner_user_id == user_id:
        raise http_error(status.HTTP_400_BAD_REQUEST, "invalid_referral", "You cannot redeem your own referral code")
    existing = db.query(ReferralRedemption).filter(ReferralRedemption.new_user_id == user_id).one_or_none()
    if existing is not None:
        raise http_error(status.HTTP_409_CONFLICT, "referral_used", "A referral was already redeemed for this customer")
    return referral, _discount("fixed", referral.reward_amount, subtotal)
