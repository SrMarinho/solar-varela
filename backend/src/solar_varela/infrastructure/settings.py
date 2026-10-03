"""Runtime configuration from environment / ``.env``."""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="SV_", extra="ignore")

    env: str = "development"
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/solar_varela"
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])
    rate_limit_create: str = "10/minute"
    rate_limit_join: str = "20/minute"
    rate_limit_commands: str = "180/minute"
    rate_limit_view: str = "300/minute"
    trust_proxy_headers: bool = False
    db_pool_size: int = 10
    log_json: bool = False

    @property
    def is_production(self) -> bool:
        return self.env == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
