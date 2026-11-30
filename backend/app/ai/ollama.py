"""Optional Ollama adapter — local open model only; falls back to DemoAIProvider."""

from __future__ import annotations

import json
import re
from typing import Any, Awaitable, Callable

import httpx

from app.ai.demo import DemoAIProvider
from app.ai.provider import AIProvider


class OllamaAIProvider(AIProvider):
    """Polishes explanations via local Ollama; structured facts stay from DemoAIProvider."""

    def __init__(self, *, base_url: str, model: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self._fallback = DemoAIProvider()

    async def _ping(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=2.0) as client:
                response = await client.get(f"{self.base_url}/api/tags")
                return response.status_code == 200
        except Exception:
            return False

    async def _chat_json(self, *, system: str, user: str) -> dict[str, Any] | None:
        payload = {
            "model": self.model,
            "stream": False,
            "format": "json",
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        try:
            async with httpx.AsyncClient(timeout=45.0) as client:
                response = await client.post(f"{self.base_url}/api/chat", json=payload)
                if response.status_code != 200:
                    return None
                body = response.json()
                content = body.get("message", {}).get("content") or body.get("response") or ""
                return _parse_json_object(content)
        except Exception:
            return None

    async def _with_polish(
        self,
        *,
        demo_coro: Callable[..., Awaitable[dict[str, Any]]],
        input_payload: dict[str, Any],
        context_ids: list[str] | None,
        task: str,
        preserve_confirmation: bool | None = None,
    ) -> dict[str, Any]:
        envelope = await demo_coro(input_payload=input_payload, context_ids=context_ids)
        if not await self._ping():
            envelope["result"]["provider"] = "demo-fallback"
            envelope["explanation"] += " Ollama unreachable; used DemoAIProvider."
            return envelope

        system = (
            "You are QuickCart retail AI. Respond with JSON only with key explanation (string). "
            "Do not invent SKUs, prices, or stock counts; use the user payload facts. "
            "Never claim inventory was updated."
        )
        user = json.dumps({"task": task, "payload": input_payload, "demo_explanation": envelope["explanation"]}, default=str)
        generated = await self._chat_json(system=system, user=user)
        if not generated or not generated.get("explanation"):
            envelope["result"]["provider"] = "demo-fallback"
            envelope["explanation"] += " Ollama returned invalid output; used DemoAIProvider."
            return envelope

        envelope["explanation"] = str(generated["explanation"])
        envelope["result"]["provider"] = "ollama"
        envelope["result"]["ollama_model"] = self.model
        if preserve_confirmation is not None:
            envelope["requires_confirmation"] = preserve_confirmation
        return envelope

    async def product_recommendations(self, *, input_payload: dict[str, Any], context_ids: list[str] | None = None) -> dict[str, Any]:
        return await self._with_polish(
            demo_coro=self._fallback.product_recommendations,
            input_payload=input_payload,
            context_ids=context_ids,
            task="Explain product recommendations",
        )

    async def shopping_assistant(self, *, input_payload: dict[str, Any], context_ids: list[str] | None = None) -> dict[str, Any]:
        return await self._with_polish(
            demo_coro=self._fallback.shopping_assistant,
            input_payload=input_payload,
            context_ids=context_ids,
            task="Answer shopper question",
        )

    async def natural_language_search(self, *, input_payload: dict[str, Any], context_ids: list[str] | None = None) -> dict[str, Any]:
        return await self._with_polish(
            demo_coro=self._fallback.natural_language_search,
            input_payload=input_payload,
            context_ids=context_ids,
            task="Explain NL search mapping",
        )

    async def meal_grocery_suggestions(self, *, input_payload: dict[str, Any], context_ids: list[str] | None = None) -> dict[str, Any]:
        return await self._with_polish(
            demo_coro=self._fallback.meal_grocery_suggestions,
            input_payload=input_payload,
            context_ids=context_ids,
            task="Explain meal grocery list",
        )

    async def demand_insights(self, *, input_payload: dict[str, Any], context_ids: list[str] | None = None) -> dict[str, Any]:
        return await self._with_polish(
            demo_coro=self._fallback.demand_insights,
            input_payload=input_payload,
            context_ids=context_ids,
            task="Narrate demand insights",
        )

    async def sales_trend_summary(self, *, input_payload: dict[str, Any], context_ids: list[str] | None = None) -> dict[str, Any]:
        return await self._with_polish(
            demo_coro=self._fallback.sales_trend_summary,
            input_payload=input_payload,
            context_ids=context_ids,
            task="Summarize sales trends",
        )

    async def low_stock_explanations(self, *, input_payload: dict[str, Any], context_ids: list[str] | None = None) -> dict[str, Any]:
        return await self._with_polish(
            demo_coro=self._fallback.low_stock_explanations,
            input_payload=input_payload,
            context_ids=context_ids,
            task="Explain low stock",
        )

    async def product_performance_insights(self, *, input_payload: dict[str, Any], context_ids: list[str] | None = None) -> dict[str, Any]:
        return await self._with_polish(
            demo_coro=self._fallback.product_performance_insights,
            input_payload=input_payload,
            context_ids=context_ids,
            task="Explain product performance",
        )

    async def draft_replenishment_recommendations(self, *, input_payload: dict[str, Any], context_ids: list[str] | None = None) -> dict[str, Any]:
        return await self._with_polish(
            demo_coro=self._fallback.draft_replenishment_recommendations,
            input_payload=input_payload,
            context_ids=context_ids,
            task="Explain draft replenishment",
            preserve_confirmation=True,
        )

    async def delivery_workload_summary(self, *, input_payload: dict[str, Any], context_ids: list[str] | None = None) -> dict[str, Any]:
        return await self._with_polish(
            demo_coro=self._fallback.delivery_workload_summary,
            input_payload=input_payload,
            context_ids=context_ids,
            task="Summarize delivery workload",
        )

    async def operational_bottleneck_explanation(self, *, input_payload: dict[str, Any], context_ids: list[str] | None = None) -> dict[str, Any]:
        return await self._with_polish(
            demo_coro=self._fallback.operational_bottleneck_explanation,
            input_payload=input_payload,
            context_ids=context_ids,
            task="Explain operational bottlenecks",
        )


def _parse_json_object(content: str) -> dict[str, Any] | None:
    text = (content or "").strip()
    if not text:
        return None
    try:
        data = json.loads(text)
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if not match:
            return None
        try:
            data = json.loads(match.group(0))
            return data if isinstance(data, dict) else None
        except json.JSONDecodeError:
            return None