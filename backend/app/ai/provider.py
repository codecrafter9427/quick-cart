"""AIProvider interface — quick-commerce AI boundary (M4)."""

from abc import ABC, abstractmethod
from typing import Any


class AIProvider(ABC):
    """Swappable AI backend. Inventory and orders stay in deterministic services."""

    @abstractmethod
    async def product_recommendations(
        self,
        *,
        input_payload: dict[str, Any],
        context_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        """Suggest products for a customer context."""

    @abstractmethod
    async def shopping_assistant(
        self,
        *,
        input_payload: dict[str, Any],
        context_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        """Q&A / help for shoppers (may include ETA narration when context supplied)."""

    @abstractmethod
    async def natural_language_search(
        self,
        *,
        input_payload: dict[str, Any],
        context_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        """Map natural-language query to catalog filters / product ids."""

    @abstractmethod
    async def meal_grocery_suggestions(
        self,
        *,
        input_payload: dict[str, Any],
        context_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        """Suggest grocery items for a meal or cuisine."""

    @abstractmethod
    async def demand_insights(
        self,
        *,
        input_payload: dict[str, Any],
        context_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        """Admin: narrate demand signals."""

    @abstractmethod
    async def sales_trend_summary(
        self,
        *,
        input_payload: dict[str, Any],
        context_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        """Admin: sales trend narration."""

    @abstractmethod
    async def low_stock_explanations(
        self,
        *,
        input_payload: dict[str, Any],
        context_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        """Admin: explain low-stock SKUs."""

    @abstractmethod
    async def product_performance_insights(
        self,
        *,
        input_payload: dict[str, Any],
        context_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        """Admin: product winners/laggards narration."""

    @abstractmethod
    async def draft_replenishment_recommendations(
        self,
        *,
        input_payload: dict[str, Any],
        context_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        """Admin: draft replenishment lines only — never mutates stock."""

    @abstractmethod
    async def delivery_workload_summary(
        self,
        *,
        input_payload: dict[str, Any],
        context_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        """Ops: partner workload narration."""

    @abstractmethod
    async def operational_bottleneck_explanation(
        self,
        *,
        input_payload: dict[str, Any],
        context_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        """Ops: picking/packing/dispatch bottlenecks."""