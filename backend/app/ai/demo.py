"""Deterministic DemoAIProvider — works offline without paid APIs."""

from __future__ import annotations

from typing import Any

from app.ai.provider import AIProvider

_PROVIDER = "demo"


def _envelope(
    *,
    result: dict[str, Any],
    explanation: str,
    sources: list[dict[str, Any]],
    requires_confirmation: bool = False,
) -> dict[str, Any]:
    return {
        "result": {**result, "provider": _PROVIDER},
        "explanation": explanation,
        "sources": sources,
        "requires_confirmation": requires_confirmation,
    }


def _product_sources(rows: list[dict[str, Any]], *, limit: int = 8) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for row in rows[:limit]:
        out.append(
            {
                "type": "product",
                "id": row.get("product_id", row.get("id", "unknown")),
                "label": row.get("name", "product"),
            }
        )
    return out or [{"type": "demo", "id": "koramangala-catalog", "label": "QuickCart Koramangala"}]


class DemoAIProvider(AIProvider):
    async def product_recommendations(
        self,
        *,
        input_payload: dict[str, Any],
        context_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        candidates = input_payload.get("candidates") or []
        cart_count = input_payload.get("cart_item_count", 0)
        names = ", ".join(c.get("name", "?") for c in candidates[:3]) or "trending Koramangala picks"
        return _envelope(
            result={
                "recommendations": candidates,
                "context_ids": context_ids or [],
            },
            explanation=(
                f"DemoAIProvider: {len(candidates)} recommendation(s) from trending catalog and cart context "
                f"({cart_count} cart item(s)). Suggested: {names}. Prices and stock come from the database; "
                "AI does not change inventory."
            ),
            sources=_product_sources(candidates),
            requires_confirmation=False,
        )

    async def shopping_assistant(
        self,
        *,
        input_payload: dict[str, Any],
        context_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        message = str(input_payload.get("message", "")).strip().lower()
        eta = input_payload.get("eta") or {}
        cart = input_payload.get("cart") or {}
        eta_minutes = eta.get("eta_minutes", 15)
        answer_parts = [
            "QuickCart demo assistant (offline).",
            f"You have {cart.get('cart_item_count', 0)} item(s) in cart.",
        ]
        if any(k in message for k in ("eta", "delivery", "arrive", "time", "how long")):
            answer_parts.append(
                f"Estimated delivery ~{eta_minutes} minutes to Koramangala "
                f"(base {eta.get('base_eta_minutes', eta_minutes)} + load adjustment)."
            )
        elif any(k in message for k in ("coupon", "discount", "promo")):
            answer_parts.append("Try coupon WELCOME50 on orders from ₹299 (demo rules apply at checkout).")
        elif any(k in message for k in ("min", "minimum", "order")):
            answer_parts.append("Minimum order amount is ₹99; free delivery from ₹399 subtotal (demo pricing).")
        elif any(k in message for k in ("cancel", "refund")):
            answer_parts.append(
                "Orders can be cancelled while picking/packing if no rider has accepted (see order status in app)."
            )
        else:
            answer_parts.append("Browse home trending items or use natural-language search for products.")
        answer = " ".join(answer_parts)
        return _envelope(
            result={"answer": answer, "eta_context": eta, "cart": cart},
            explanation="Deterministic DemoAIProvider Q&A from cart and store ETA signals — not legal or medical advice.",
            sources=[
                {"type": "store", "id": eta.get("store_code", "QC-KOR"), "label": eta.get("store_name", "QuickCart")},
            ],
            requires_confirmation=False,
        )

    async def natural_language_search(
        self,
        *,
        input_payload: dict[str, Any],
        context_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        query = input_payload.get("query", "")
        filters = input_payload.get("filters") or {}
        match_count = input_payload.get("match_count", len(context_ids or []))
        return _envelope(
            result={
                "query": query,
                "filters": filters,
                "product_ids": context_ids or input_payload.get("product_ids") or [],
                "match_count": match_count,
            },
            explanation=(
                f"DemoAIProvider mapped '{query}' to catalog filters {filters} with {match_count} product match(es). "
                "Use GET /search with these filters — AI does not execute SQL."
            ),
            sources=_product_sources([{"product_id": pid, "name": pid} for pid in (context_ids or [])[:5]]),
            requires_confirmation=False,
        )

    async def meal_grocery_suggestions(
        self,
        *,
        input_payload: dict[str, Any],
        context_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        meal = input_payload.get("meal_or_cuisine", "meal")
        products = input_payload.get("products") or []
        return _envelope(
            result={"meal_or_cuisine": meal, "suggested_products": products},
            explanation=(
                f"DemoAIProvider: {len(products)} grocery item(s) aligned with '{meal}' using category heuristics. "
                "Adjust quantities in cart before checkout."
            ),
            sources=_product_sources(products),
            requires_confirmation=False,
        )

    async def demand_insights(
        self,
        *,
        input_payload: dict[str, Any],
        context_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        orders = input_payload.get("orders_in_window", 0)
        low = input_payload.get("low_stock_count", 0)
        trending = input_payload.get("trending_sku_count", 0)
        return _envelope(
            result=dict(input_payload),
            explanation=(
                f"Demand snapshot (demo): {orders} order(s) in window, {trending} trending SKU(s), "
                f"{low} low-stock SKU(s). Narration only — no stock or order mutations."
            ),
            sources=[{"type": "orders", "id": "aggregated", "label": "Order history"}],
            requires_confirmation=False,
        )

    async def sales_trend_summary(
        self,
        *,
        input_payload: dict[str, Any],
        context_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        categories = input_payload.get("by_category") or []
        top = categories[0] if categories else None
        top_name = top.get("category", "n/a") if top else "n/a"
        return _envelope(
            result=dict(input_payload),
            explanation=(
                f"Sales trend (demo): top category by revenue is {top_name}. "
                f"{len(categories)} categor(ies) with sales in the last "
                f"{input_payload.get('lookback_days', 30)} day(s)."
            ),
            sources=[{"type": "category", "id": c.get("slug", "cat"), "label": c.get("category", "category")} for c in categories[:5]],
            requires_confirmation=False,
        )

    async def low_stock_explanations(
        self,
        *,
        input_payload: dict[str, Any],
        context_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        count = input_payload.get("count", 0)
        items = input_payload.get("items") or []
        sample = items[0]["name"] if items else "none"
        return _envelope(
            result=dict(input_payload),
            explanation=(
                f"Low stock (demo): {count} SKU(s) at or below reorder level. "
                f"Most urgent example: {sample}. Review replenishment draft before adjusting stock."
            ),
            sources=_product_sources(items),
            requires_confirmation=False,
        )

    async def product_performance_insights(
        self,
        *,
        input_payload: dict[str, Any],
        context_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        ranked = input_payload.get("ranked") or []
        leader = ranked[0] if ranked else None
        leader_name = leader.get("name", "n/a") if leader else "n/a"
        return _envelope(
            result=dict(input_payload),
            explanation=(
                f"Product performance (demo): leader by units sold is {leader_name}. "
                "Use replenishment draft for restock suggestions — confirm before any write."
            ),
            sources=_product_sources(ranked),
            requires_confirmation=False,
        )

    async def draft_replenishment_recommendations(
        self,
        *,
        input_payload: dict[str, Any],
        context_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        lines = input_payload.get("lines") or []
        return _envelope(
            result={"draft_lines": lines, "draft_only": True, "stock_changed": False},
            explanation=(
                f"Draft replenishment (demo): {len(lines)} line(s) suggested from low-stock signals. "
                "This is a draft only — set requires_confirmation and apply via admin inventory tools; "
                "AI never updates quantity_on_hand."
            ),
            sources=_product_sources(lines),
            requires_confirmation=True,
        )

    async def delivery_workload_summary(
        self,
        *,
        input_payload: dict[str, Any],
        context_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        open_total = (input_payload.get("open_assignments") or {}).get("open_total", 0)
        in_flight = input_payload.get("in_flight_orders", 0)
        return _envelope(
            result=dict(input_payload),
            explanation=(
                f"Delivery workload (demo): {open_total} open assignment(s), {in_flight} in-flight order(s). "
                f"Store ETA baseline ~{input_payload.get('store_eta_minutes', 15)} minutes."
            ),
            sources=[{"type": "delivery", "id": "assignments", "label": "Open assignments"}],
            requires_confirmation=False,
        )

    async def operational_bottleneck_explanation(
        self,
        *,
        input_payload: dict[str, Any],
        context_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        pipe = input_payload.get("order_pipeline") or {}
        picking = pipe.get("picking", 0)
        packed = pipe.get("packed", 0)
        bottleneck = "picking" if picking >= packed else "dispatch/packing"
        return _envelope(
            result=dict(input_payload),
            explanation=(
                f"Ops bottlenecks (demo): {picking} picking, {packed} packed. "
                f"Likely friction: {bottleneck}. Low-stock count {input_payload.get('low_stock_count', 0)} "
                "may slow picking if not replenished."
            ),
            sources=[{"type": "orders", "id": "pipeline", "label": "Order FSM pipeline"}],
            requires_confirmation=False,
        )