from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration with environment-only secret injection."""

    app_env: str = Field(default="local", alias="APP_ENV")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    service_name: str = Field(default="agentops-api", alias="SERVICE_NAME")
    app_version: str = Field(default="0.1.0", alias="APP_VERSION")
    model_base_url: str | None = Field(default=None, alias="MODEL_BASE_URL")
    model_api_key: str | None = Field(default=None, alias="MODEL_API_KEY")
    model_name: str | None = Field(default=None, alias="MODEL_NAME")
    model_provider: str = Field(default="mock", alias="MODEL_PROVIDER")
    model_timeout_seconds: float = Field(default=30.0, alias="MODEL_TIMEOUT_SECONDS")
    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")
    qdrant_url: str = Field(default="http://localhost:6333", alias="QDRANT_URL")
    database_url: str = Field(default="sqlite:///./data/agentops.db", alias="DATABASE_URL")
    auth_api_keys: str = Field(default="", alias="AUTH_API_KEYS")
    readiness_require_external: bool = Field(default=False, alias="READINESS_REQUIRE_EXTERNAL")
    readiness_require_database: bool = Field(default=False, alias="READINESS_REQUIRE_DATABASE")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        populate_by_name=True,
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
