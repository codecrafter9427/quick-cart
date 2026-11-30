"""AI request/response schemas — standard envelope for /api/v1/ai/*."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class AIResultEnvelope(BaseModel):
    result: Any
    explanation: str
    sources: list[dict[str, Any]] = Field(default_factory=list)
    requires_confirmation: bool = False


class RecommendationsRequest(BaseModel):
    user_id: UUID | None = None


class ShoppingAssistantRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)


class NaturalLanguageSearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=500)


class MealSuggestionsRequest(BaseModel):
    meal_or_cuisine: str = Field(..., min_length=1, max_length=200)


class AdminInsightRequest(BaseModel):
    """Optional lookback for time-windowed admin insights."""

    lookback_days: int = Field(default=30, ge=1, le=365)