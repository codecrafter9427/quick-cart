"""Application settings from environment (placeholders — see .env.example)."""

from decimal import Decimal
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "postgresql+psycopg://quickcart:quickcart@localhost:5438/quickcart"
    jwt_secret: str = "change-me-demo-secret"
    jwt_access_token_hours: int = 24
    demo_mode: bool = True
    demo_admin_email: str = "admin@demo.quickcart.local"
    demo_admin_password: str = "demo-password"
    password_min_length: int = 10
    login_rate_limit_per_minute: int = 10
    ai_rate_limit_per_minute: int = 30
    api_host: str = "0.0.0.0"
    api_port: int = 8006
    cors_origins: str = "http://localhost:3006"
    ai_provider: str = "demo"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2"
    demo_otp_code: str = "123456"

    min_order_amount: Decimal = Decimal("99")
    free_delivery_threshold: Decimal = Decimal("399")
    delivery_fee: Decimal = Decimal("29")
    tax_rate: Decimal = Decimal("0.05")


@lru_cache
def get_settings() -> Settings:
    return Settings()