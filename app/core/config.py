"""Application settings loaded from environment variables."""

from functools import lru_cache

from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration for the price list generator service."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    log_level: str = "INFO"

    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/pricelist"
    redis_url: str = "redis://localhost:6379/0"
    rabbitmq_url: str = "amqp://guest:guest@localhost:5672/"
    rabbitmq_queue: str = "price_list.generation"
    pricing_api_url: str = "http://localhost:8001"

    stale_after_seconds: int = 720_000
    redis_html_ttl_seconds: int = 864_000
    redis_lock_ttl_seconds: int = 600
    redis_processing_ttl_seconds: int = 1800

    external_api_max_concurrent: int = 20
    external_api_timeout_seconds: int = 300
    retry_max_attempts: int = 3
    retry_backoff_seconds: str = "1,2,4"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def retry_backoff_list(self) -> list[float]:
        """Parse comma-separated backoff intervals into a list of seconds."""
        return [float(x.strip()) for x in self.retry_backoff_seconds.split(",")]


@lru_cache
def get_settings() -> Settings:
    """Return cached settings singleton."""
    return Settings()


settings = get_settings()
