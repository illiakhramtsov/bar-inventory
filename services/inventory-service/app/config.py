from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Налаштування сервісу, читаються зі змінних оточення."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "inventory-service"
    database_url: str = "postgresql+psycopg://bar:bar@localhost:5432/bar_inventory"
    seed_demo_data: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()
