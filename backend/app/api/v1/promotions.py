"""Admin coupon, campaign, and referral configuration."""

from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies import AuthContext, require_role
from app.models import Campaign, Coupon, LoyaltyConfig, ReferralCode
from app.models.mixins import utc_now

router = APIRouter(prefix="/admin/promotions", tags=["promotions"])


class CouponBody(BaseModel):
    code: str = Field(min_length=2, max_length=32)
    description: str
    discount_type: str = Field(pattern="^(percent|fixed)$")
    discount_value: Decimal
    min_order_amount: Decimal = Decimal("0")
    starts_at: datetime
    ends_at: datetime
    usage_limit: int | None = None


class CampaignBody(BaseModel):
    code: str
    name: str
    discount_type: str = Field(pattern="^(percent|fixed)$")
    discount_value: Decimal
    min_order_amount: Decimal = Decimal("0")
    usage_limit: int | None = None
    per_customer_limit: int = 1
    scope_type: str = "order"
    scope_id: str | None = None
    starts_at: datetime
    ends_at: datetime


class ReferralBody(BaseModel):
    code: str
    owner_user_id: str
    reward_amount: Decimal


class LoyaltyBody(BaseModel):
    points_per_rupee: int = Field(ge=0, le=100)


@router.get("/coupons")
def list_coupons(db: Session = Depends(get_db), _: AuthContext = Depends(require_role("admin"))) -> dict:
    rows = db.query(Coupon).order_by(Coupon.code).all()
    return {"items": [{"id": str(row.id), "code": row.code, "is_active": row.is_active} for row in rows]}


@router.post("/coupons", status_code=201)
def create_coupon(body: CouponBody, db: Session = Depends(get_db), _: AuthContext = Depends(require_role("admin"))) -> dict:
    row = Coupon(
        code=body.code.strip().upper(),
        description=body.description,
        discount_type=body.discount_type,
        discount_value=body.discount_value,
        min_order_amount=body.min_order_amount,
        starts_at=body.starts_at,
        ends_at=body.ends_at,
        usage_limit=body.usage_limit,
        is_active=True,
    )
    db.add(row)
    db.commit()
    return {"id": str(row.id), "code": row.code}


@router.post("/campaigns", status_code=201)
def create_campaign(body: CampaignBody, db: Session = Depends(get_db), _: AuthContext = Depends(require_role("admin"))) -> dict:
    import uuid

    row = Campaign(
        code=body.code.strip().upper(),
        name=body.name,
        discount_type=body.discount_type,
        discount_value=body.discount_value,
        min_order_amount=body.min_order_amount,
        usage_limit=body.usage_limit,
        per_customer_limit=body.per_customer_limit,
        scope_type=body.scope_type,
        scope_id=uuid.UUID(body.scope_id) if body.scope_id else None,
        starts_at=body.starts_at,
        ends_at=body.ends_at,
        is_active=True,
    )
    db.add(row)
    db.commit()
    return {"id": str(row.id), "code": row.code}


@router.post("/referrals", status_code=201)
def create_referral(body: ReferralBody, db: Session = Depends(get_db), _: AuthContext = Depends(require_role("admin"))) -> dict:
    import uuid

    row = ReferralCode(
        code=body.code.strip().upper(),
        owner_user_id=uuid.UUID(body.owner_user_id),
        reward_amount=body.reward_amount,
    )
    db.add(row)
    db.commit()
    return {"id": str(row.id), "code": row.code}


@router.put("/loyalty")
def set_loyalty(body: LoyaltyBody, db: Session = Depends(get_db), _: AuthContext = Depends(require_role("admin"))) -> dict:
    row = db.query(LoyaltyConfig).first()
    if row is None:
        row = LoyaltyConfig(points_per_rupee=body.points_per_rupee, created_at=utc_now(), updated_at=utc_now())
        db.add(row)
    else:
        row.points_per_rupee = body.points_per_rupee
    db.commit()
    return {"points_per_rupee": row.points_per_rupee}
