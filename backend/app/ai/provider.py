"""AIProvider interface — quick-commerce AI boundary (M1 stubs)."""

from abc import ABC, abstractmethod
from typing import Any


class AIProvider(ABC):
    """Swappable AI backend for recommendations and support (M2+)."""

    @abstractmethod
    async def product_recommendations(
        self,
        *,
        input_payload: dict[str, Any],
        context_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        """Suggest products for a customer context."""

    @abstractmethod
    async def delivery_eta_explanation(
        self,
        *,
        input_payload: dict[str, Any],
    ) -> dict[str, Any]:
        """Explain delivery ETA factors (deterministic ETA stays in services)."""