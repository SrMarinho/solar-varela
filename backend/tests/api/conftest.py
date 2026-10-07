from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from alembic import command
from alembic.config import Config
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from solar_varela.api.main import create_app
from solar_varela.infrastructure.settings import Settings


class TestEnv(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="SV_", extra="ignore")

    test_database_url: str | None = None


@pytest.fixture(scope="session")
def database_url() -> str:
    url = TestEnv().test_database_url
    if not url:
        pytest.skip("SV_TEST_DATABASE_URL not configured")
    config = Config("alembic.ini")
    config.cmd_opts = type("Opts", (), {"x": [f"url={url}"]})()  # type: ignore[assignment]
    command.upgrade(config, "head")
    return url


@pytest.fixture(scope="session")
def archive_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("archive")


@pytest.fixture(scope="session")
async def app(database_url: str, archive_dir: Path) -> AsyncIterator[Any]:
    application = create_app(
        Settings(
            env="test",
            database_url=database_url,
            db_pool_size=5,
            ws_auth_timeout=0.5,
            bot_think_seconds=(0.01, 0.02),
            archive_dir=str(archive_dir),
        )
    )
    async with application.router.lifespan_context(application):
        yield application


@pytest.fixture(autouse=True)
async def clean_db(database_url: str) -> AsyncIterator[None]:
    engine = create_async_engine(database_url)
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "TRUNCATE matches, match_events, players, notebooks, accounts, "
                "account_sessions, account_tokens, match_results, "
                "match_participant_results, account_metrics CASCADE"
            )
        )
    await engine.dispose()
    yield


@pytest.fixture
async def client(app: Any) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
        yield http
