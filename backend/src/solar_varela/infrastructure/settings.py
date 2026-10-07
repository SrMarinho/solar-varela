"""Runtime configuration from environment / ``.env``."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="SV_", extra="ignore")

    env: str = "development"
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/solar_varela"
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )
    rate_limit_create: str = "10/minute"
    rate_limit_join: str = "20/minute"
    rate_limit_commands: str = "180/minute"
    rate_limit_view: str = "300/minute"
    rate_limit_auth: str = "10/minute"
    trust_proxy_headers: bool = False
    db_pool_size: int = 10
    log_json: bool = False
    # Realtime: "postgres" fans out across workers (LISTEN/NOTIFY); "memory" is one process.
    notifier: Literal["postgres", "memory"] = "postgres"
    ws_enabled: bool = True
    # Extra browser origins allowed to open the WebSocket (e.g. an ngrok tunnel URL).
    ws_extra_origins: list[str] = Field(default_factory=list)
    ws_max_connections: int = 500
    ws_auth_timeout: float = 5.0
    # Bots wait this long (min, max seconds) before acting, so people can follow them.
    bot_think_seconds: tuple[float, float] = (0.8, 2.0)
    # Every finished match is saved here as JSON for the balance report; empty disables.
    archive_dir: str = "var/matches/live"
    web_base_url: str = "http://localhost:5173"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from: str = "Solar Varela <no-reply@solar-varela.local>"
    smtp_starttls: bool = True

    @property
    def ws_origins(self) -> set[str]:
        return {o.rstrip("/") for o in [*self.cors_origins, *self.ws_extra_origins]}

    @property
    def is_production(self) -> bool:
        return self.env == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
