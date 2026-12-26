"""Application configuration loaded from environment variables."""

from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed runtime settings for Queue Cure AI Assistant."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: str = "development"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Google Gemini API
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    gemini_timeout_seconds: int = 20

    # MongoDB
    mongodb_uri: str = ""
    mongodb_db_name: str = "queue_cure_ai"
    mongodb_server_selection_timeout_ms: int = 3000

    # Live Queue Data Source ("mongodb", "external_api", "unavailable")
    queue_data_source: str = "mongodb"
    external_queue_api_url: str = ""
    external_queue_api_key: str = ""

    # Security & Auth
    jwt_secret: str = "dev-only-insecure-secret-change-me"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 120
    internal_api_key: str = ""

    # Development seeding (only runs when MongoDB is connected & collections are empty)
    seed_dev_data: bool = True
    default_clinic_id: str = "clinic-main"

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def gemini_configured(self) -> bool:
        return bool(self.gemini_api_key and self.gemini_api_key.strip())

    @property
    def mongodb_configured(self) -> bool:
        return bool(self.mongodb_uri and self.mongodb_uri.strip())


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
