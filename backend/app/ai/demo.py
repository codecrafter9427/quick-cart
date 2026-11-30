"""Deterministic DemoAIProvider — works offline without paid APIs."""

from __future__ import annotations

from typing import Any

from app.ai.provider import AIProvider


class DemoAIProvider(AIProvider):
    async def product_recommendations(
        self,
        *,
        input_payload: dict[str, Any],
        context_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        cart_count = input_payload.get("cart_item_count", 0)
        return {
            "result": {
                "recommendations": [
                    {"sku_hint": "trending-snacks", "reason": "Popular in Koramangala dark store (demo)"},
                    {"sku_hint": "fresh-produce", "reason": "Frequently bought with your cart (demo)"},
                ],
                "provider": "demo",
                "context_ids": context_ids or [],
            },
            "explanation": (
                f"DemoAIProvider: {cart_count} item(s) in cart. "
                "Recommendations are static portfolio stubs until M2 catalog intelligence."
            ),
            "sources": [{"type": "demo", "id": "seed-catalog", "label": "QuickCart Koramangala"}],
            "requires_confirmation": False,
        }

    async def delivery_eta_explanation(
        self,
        *,
        input_payload: dict[str, Any],
    ) -> dict[str, Any]:
        eta = input_payload.get("eta_minutes", 15)
        return {
            "result": {"eta_minutes": eta, "provider": "demo"},
            "explanation": (
                f"DemoAIProvider: ETA ~{eta} minutes based on store load and distance "
                "(simulated; real routing arrives in later milestones)."
            ),
            "sources": [{"type": "store", "id": "koramangala", "label": "QuickCart Koramangala"}],
            "requires_confirmation": False,
        }