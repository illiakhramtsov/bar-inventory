from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Налаштування сервісу, читаються зі змінних оточення."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "analytics-service"
    inventory_url: str = "http://localhost:8000"
    redis_url: str = "redis://localhost:6379/0"
    cache_ttl_seconds: int = 30
    http_timeout_seconds: float = 5.0


@lru_cache
def get_settings() -> Settings:
    return Settings()
