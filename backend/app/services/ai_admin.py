"""Admin / ops AI orchestration."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.ai.provider import AIProvider
from app.services import ai_signals


async def run_demand_insights(
    db: Session,
    provider: AIProvider,
    *,
    lookback_days: int,
) -> dict[str, Any]:
    payload = ai_signals.demand_signals(db, lookback_days=lookback_days)
    envelope = await provider.demand_insights(input_payload=payload, context_ids=[])
    envelope["result"].update(payload)
    envelope["result"]["labeled_ai"] = True
    return envelope


async def run_sales_summary(
    db: Session,
    provider: AIProvider,
    *,
    lookback_days: int,
) -> dict[str, Any]:
    categories = ai_signals.sales_by_category(db, lookback_days=lookback_days)
    top_products = ai_signals.product_sales_rank(db, lookback_days=lookback_days, limit=5)
    payload = {
        "lookback_days": lookback_days,
        "by_category": categories,
        "top_products": top_products,
    }
    envelope = await provider.sales_trend_summary(input_payload=payload, context_ids=[])
    envelope["result"].update(payload)
    envelope["result"]["labeled_ai"] = True
    return envelope


async def run_low_stock(
    db: Session,
    provider: AIProvider,
) -> dict[str, Any]:
    items = ai_signals.list_low_stock(db)
    envelope = await provider.low_stock_explanations(
        input_payload={"items": items, "count": len(items)},
        context_ids=[i["product_id"] for i in items],
    )
    envelope["result"]["items"] = items
    envelope["result"]["labeled_ai"] = True
    return envelope


async def run_product_performance(
    db: Session,
    provider: AIProvider,
    *,
    lookback_days: int,
) -> dict[str, Any]:
    ranked = ai_signals.product_sales_rank(db, lookback_days=lookback_days)
    payload = {"lookback_days": lookback_days, "ranked": ranked}
    envelope = await provider.product_performance_insights(input_payload=payload, context_ids=[])
    envelope["result"].update(payload)
    envelope["result"]["labeled_ai"] = True
    return envelope


async def run_replenishment_draft(
    db: Session,
    provider: AIProvider,
) -> dict[str, Any]:
    lines = ai_signals.draft_replenishment_lines(db)
    envelope = await provider.draft_replenishment_recommendations(
        input_payload={"lines": lines, "draft_only": True},
        context_ids=[ln["product_id"] for ln in lines],
    )
    envelope["result"]["lines"] = lines
    envelope["result"]["labeled_ai"] = True
    envelope["result"]["stock_changed"] = False
    envelope["requires_confirmation"] = True
    return envelope


async def run_delivery_workload(
    db: Session,
    provider: AIProvider,
) -> dict[str, Any]:
    payload = ai_signals.delivery_workload_payload(db)
    envelope = await provider.delivery_workload_summary(input_payload=payload, context_ids=[])
    envelope["result"].update(payload)
    envelope["result"]["labeled_ai"] = True
    return envelope


async def run_ops_bottlenecks(
    db: Session,
    provider: AIProvider,
) -> dict[str, Any]:
    payload = ai_signals.ops_bottleneck_payload(db)
    envelope = await provider.operational_bottleneck_explanation(input_payload=payload, context_ids=[])
    envelope["result"].update(payload)
    envelope["result"]["labeled_ai"] = True
    return envelope


async def run_demand_forecast(db: Session, provider: AIProvider) -> dict[str, Any]:
    payload = ai_signals.demand_signals(db, lookback_days=14)
    envelope = await provider.demand_insights(input_payload=payload, context_ids=[])
    envelope["result"].update(payload)
    envelope["result"]["labeled_ai"] = True
    envelope["result"]["writes"] = []
    envelope["requires_confirmation"] = True
    envelope["explanation"] = (
        str(envelope.get("explanation", ""))
        + " Forecast is explanatory only and does not change inventory, prices, or payments."
    )
    return envelope


async def run_ticket_draft(db: Session, provider: AIProvider, *, ticket_id: str) -> dict[str, Any]:
    from uuid import UUID

    from app.models import SupportTicket

    ticket = db.query(SupportTicket).filter(SupportTicket.id == UUID(ticket_id)).one_or_none()
    payload = {
        "message": ticket.subject if ticket is not None else "missing ticket",
        "category": ticket.category if ticket is not None else None,
    }
    envelope = await provider.shopping_assistant(input_payload=payload, context_ids=[ticket_id])
    envelope["result"]["draft"] = envelope.get("explanation", "")
    envelope["result"]["applied"] = False
    envelope["result"]["writes"] = []
    envelope["requires_confirmation"] = True
    return envelope