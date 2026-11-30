"""Coupon validation."""

from __future__ import annotations

from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.dependencies import AuthContext, get_auth_context
from app.db.session import get_db
from app.schemas.cart import CouponValidateBody, CouponValidateResponse
from app.services.pricing import validate_coupon

router = APIRouter(prefix="/coupons", tags=["coupons"])


@router.post("/validate", response_model=CouponValidateResponse)
def validate_coupon_endpoint(
    body: CouponValidateBody,
    db: Session = Depends(get_db),
    _auth: AuthContext = Depends(get_auth_context),
) -> CouponValidateResponse:
    subtotal = body.subtotal if body.subtotal is not None else Decimal("0")
    try:
        coupon, discount = validate_coupon(db, body.code, subtotal, raise_on_invalid=True)
    except Exception as exc:
        from fastapi import HTTPException

        if isinstance(exc, HTTPException):
            detail = exc.detail
            if isinstance(detail, dict) and "error" in detail:
                return CouponValidateResponse(
                    valid=False,
                    discount_amount=Decimal("0"),
                    message=detail["error"].get("message"),
                )
        raise

    return CouponValidateResponse(
        valid=True,
        code=coupon.code if coupon else None,
        discount_amount=discount,
        message="Coupon applied",
    )