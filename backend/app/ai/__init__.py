"""AI provider factory — DemoAIProvider by default."""

from app.ai.demo import DemoAIProvider
from app.ai.provider import AIProvider
from app.config import get_settings


def get_ai_provider() -> AIProvider:
    settings = get_settings()
    if settings.ai_provider.lower() != "demo":
        return DemoAIProvider()
    return DemoAIProvider()


__all__ = ["AIProvider", "DemoAIProvider", "get_ai_provider"]