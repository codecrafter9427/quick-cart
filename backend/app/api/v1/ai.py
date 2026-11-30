"""AI endpoints — recommendations, admin insights, ops summaries (auth + rate limit)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.ai.provider import AIProvider
from app.db.session import get_db
from app.dependencies import (
    AuthContext,
    enforce_ai_rate_limit,
    get_provider,
    require_role_with_ai_rate,
)
from app.errors import http_error
from app.models import User
from app.schemas.ai import (
    AdminInsightRequest,
    AIResultEnvelope,
    MealSuggestionsRequest,
    NaturalLanguageSearchRequest,
    RecommendationsRequest,
    ShoppingAssistantRequest,
)
from app.services import ai_admin, ai_customer

router = APIRouter(prefix="/ai", tags=["ai"])

require_admin_ai = require_role_with_ai_rate("admin")
require_ops_ai = require_role_with_ai_rate("admin", "delivery_partner")


def _validate_envelope(envelope: dict[str, Any]) -> dict[str, Any]:
    return AIResultEnvelope.model_validate(envelope).model_dump()


@router.post("/recommendations", response_model=AIResultEnvelope)
async def ai_recommendations(
    body: RecommendationsRequest,
    auth: AuthContext = Depends(enforce_ai_rate_limit),
    db: Session = Depends(get_db),
    provider: AIProvider = Depends(get_provider),
) -> dict[str, Any]:
    target_id = body.user_id or auth.user_id
    if target_id != auth.user_id and auth.role != "admin":
        raise http_error(status.HTTP_403_FORBIDDEN, "forbidden", "Cannot request recommendations for another user")
    if body.user_id is not None:
        exists = db.query(User.id).filter(User.id == target_id, User.is_active.is_(True)).scalar()
        if exists is None:
            raise http_error(status.HTTP_404_NOT_FOUND, "not_found", "User not found")
    envelope = await ai_customer.run_recommendations(db, provider, user_id=target_id)
    return _validate_envelope(envelope)


@router.post("/shopping-assistant", response_model=AIResultEnvelope)
async def ai_shopping_assistant(
    body: ShoppingAssistantRequest,
    auth: AuthContext = Depends(enforce_ai_rate_limit),
    db: Session = Depends(get_db),
    provider: AIProvider = Depends(get_provider),
) -> dict[str, Any]:
    _ = auth
    envelope = await ai_customer.run_shopping_assistant(
        db, provider, user_id=auth.user_id, message=body.message
    )
    return _validate_envelope(envelope)


@router.post("/nl-search", response_model=AIResultEnvelope)
async def ai_nl_search(
    body: NaturalLanguageSearchRequest,
    auth: AuthContext = Depends(enforce_ai_rate_limit),
    db: Session = Depends(get_db),
    provider: AIProvider = Depends(get_provider),
) -> dict[str, Any]:
    _ = auth
    envelope = await ai_customer.run_nl_search(db, provider, query=body.query)
    return _validate_envelope(envelope)


@router.post("/meal-suggestions", response_model=AIResultEnvelope)
async def ai_meal_suggestions(
    body: MealSuggestionsRequest,
    auth: AuthContext = Depends(enforce_ai_rate_limit),
    db: Session = Depends(get_db),
    provider: AIProvider = Depends(get_provider),
) -> dict[str, Any]:
    _ = auth
    envelope = await ai_customer.run_meal_suggestions(db, provider, meal_or_cuisine=body.meal_or_cuisine)
    return _validate_envelope(envelope)


@router.post("/demand-insights", response_model=AIResultEnvelope)
async def ai_demand_insights(
    body: AdminInsightRequest,
    auth: AuthContext = Depends(require_admin_ai),
    db: Session = Depends(get_db),
    provider: AIProvider = Depends(get_provider),
) -> dict[str, Any]:
    _ = auth
    envelope = await ai_admin.run_demand_insights(db, provider, lookback_days=body.lookback_days)
    return _validate_envelope(envelope)


@router.post("/sales-summary", response_model=AIResultEnvelope)
async def ai_sales_summary(
    body: AdminInsightRequest,
    auth: AuthContext = Depends(require_admin_ai),
    db: Session = Depends(get_db),
    provider: AIProvider = Depends(get_provider),
) -> dict[str, Any]:
    _ = auth
    envelope = await ai_admin.run_sales_summary(db, provider, lookback_days=body.lookback_days)
    return _validate_envelope(envelope)


@router.post("/low-stock", response_model=AIResultEnvelope)
async def ai_low_stock(
    auth: AuthContext = Depends(require_admin_ai),
    db: Session = Depends(get_db),
    provider: AIProvider = Depends(get_provider),
) -> dict[str, Any]:
    _ = auth
    envelope = await ai_admin.run_low_stock(db, provider)
    return _validate_envelope(envelope)


@router.post("/product-performance", response_model=AIResultEnvelope)
async def ai_product_performance(
    body: AdminInsightRequest,
    auth: AuthContext = Depends(require_admin_ai),
    db: Session = Depends(get_db),
    provider: AIProvider = Depends(get_provider),
) -> dict[str, Any]:
    _ = auth
    envelope = await ai_admin.run_product_performance(db, provider, lookback_days=body.lookback_days)
    return _validate_envelope(envelope)


@router.post("/replenishment-draft", response_model=AIResultEnvelope)
async def ai_replenishment_draft(
    auth: AuthContext = Depends(require_admin_ai),
    db: Session = Depends(get_db),
    provider: AIProvider = Depends(get_provider),
) -> dict[str, Any]:
    _ = auth
    envelope = await ai_admin.run_replenishment_draft(db, provider)
    return _validate_envelope(envelope)


@router.post("/delivery-workload", response_model=AIResultEnvelope)
async def ai_delivery_workload(
    auth: AuthContext = Depends(require_ops_ai),
    db: Session = Depends(get_db),
    provider: AIProvider = Depends(get_provider),
) -> dict[str, Any]:
    _ = auth
    envelope = await ai_admin.run_delivery_workload(db, provider)
    return _validate_envelope(envelope)


@router.post("/ops-bottlenecks", response_model=AIResultEnvelope)
async def ai_ops_bottlenecks(
    auth: AuthContext = Depends(require_ops_ai),
    db: Session = Depends(get_db),
    provider: AIProvider = Depends(get_provider),
) -> dict[str, Any]:
    _ = auth
    envelope = await ai_admin.run_ops_bottlenecks(db, provider)
    return _validate_envelope(envelope)


@router.post("/demand-forecast", response_model=AIResultEnvelope)
async def ai_demand_forecast(
    auth: AuthContext = Depends(require_admin_ai),
    db: Session = Depends(get_db),
    provider: AIProvider = Depends(get_provider),
) -> dict[str, Any]:
    _ = auth
    envelope = await ai_admin.run_demand_forecast(db, provider)
    return _validate_envelope(envelope)


@router.post("/ticket-draft", response_model=AIResultEnvelope)
async def ai_ticket_draft(
    body: dict[str, str],
    auth: AuthContext = Depends(require_admin_ai),
    db: Session = Depends(get_db),
    provider: AIProvider = Depends(get_provider),
) -> dict[str, Any]:
    _ = auth
    envelope = await ai_admin.run_ticket_draft(db, provider, ticket_id=body["ticket_id"])
    return _validate_envelope(envelope)