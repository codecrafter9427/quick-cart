"""Customer-facing AI orchestration — gather DB context, call provider."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.ai.provider import AIProvider
from app.services import ai_signals


async def run_recommendations(
    db: Session,
    provider: AIProvider,
    *,
    user_id: uuid.UUID,
) -> dict[str, Any]:
    candidates = ai_signals.build_recommendation_candidates(db, user_id=user_id)
    ctx = ai_signals.cart_context(db, user_id)
    envelope = await provider.product_recommendations(
        input_payload={"candidates": candidates, **ctx},
        context_ids=[c["product_id"] for c in candidates],
    )
    envelope["result"]["products"] = candidates
    envelope["result"]["labeled_ai"] = True
    return envelope


async def run_shopping_assistant(
    db: Session,
    provider: AIProvider,
    *,
    user_id: uuid.UUID,
    message: str,
) -> dict[str, Any]:
    eta_ctx = ai_signals.store_eta_context(db)
    cart = ai_signals.cart_context(db, user_id)
    envelope = await provider.shopping_assistant(
        input_payload={
            "message": message,
            "cart": cart,
            "eta": eta_ctx,
        },
        context_ids=[],
    )
    envelope["result"]["labeled_ai"] = True
    return envelope


async def run_nl_search(
    db: Session,
    provider: AIProvider,
    *,
    query: str,
) -> dict[str, Any]:
    parsed = ai_signals.parse_nl_search(db, query)
    envelope = await provider.natural_language_search(
        input_payload=parsed,
        context_ids=parsed.get("product_ids") or [],
    )
    envelope["result"]["filters"] = parsed["filters"]
    envelope["result"]["product_ids"] = parsed["product_ids"]
    envelope["result"]["match_count"] = parsed["match_count"]
    envelope["result"]["labeled_ai"] = True
    return envelope


async def run_meal_suggestions(
    db: Session,
    provider: AIProvider,
    *,
    meal_or_cuisine: str,
) -> dict[str, Any]:
    products = ai_signals.meal_suggestion_products(db, meal_or_cuisine)
    envelope = await provider.meal_grocery_suggestions(
        input_payload={"meal_or_cuisine": meal_or_cuisine, "products": products},
        context_ids=[p["product_id"] for p in products],
    )
    envelope["result"]["products"] = products
    envelope["result"]["labeled_ai"] = True
    return envelope