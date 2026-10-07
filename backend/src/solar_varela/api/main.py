"""FastAPI application factory."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import structlog
from dishka import make_async_container
from dishka.integrations.fastapi import FastapiProvider, setup_dishka
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi.middleware import SlowAPIMiddleware

from solar_varela.api.di import AppProvider, RequestProvider
from solar_varela.api.errors import install_error_handlers
from solar_varela.api.routers import accounts, catalog, matches, realtime
from solar_varela.api.security import limiter, security_headers
from solar_varela.application.analysis.live import MatchArchiver
from solar_varela.application.bots.runner import BotRunner
from solar_varela.application.ports import ChangeBus, UnitOfWorkFactory
from solar_varela.application.realtime.hub import RealtimeHub
from solar_varela.application.realtime.supervisor import MatchSupervisor
from solar_varela.infrastructure.settings import Settings, get_settings


def configure_logging(settings: Settings) -> None:
    renderer: structlog.typing.Processor = (
        structlog.processors.JSONRenderer()
        if settings.log_json
        else structlog.dev.ConsoleRenderer()
    )
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.format_exc_info,
            renderer,
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
    )


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        container = app.state.dishka_container
        bus = await container.get(ChangeBus)
        hub = await container.get(RealtimeHub)
        supervisor = await container.get(MatchSupervisor)
        supervisor.add_hook(await container.get(BotRunner))
        supervisor.add_hook(await container.get(MatchArchiver))
        bus.subscribe(hub.on_change)
        bus.subscribe(supervisor.on_change)
        await bus.start()
        uows = await container.get(UnitOfWorkFactory)
        async with uows() as uow:
            reconciled = await uow.results.reconcile()
            await uow.commit()
        if reconciled:
            logging.getLogger(__name__).info("reconciled %d match results", reconciled)
        await supervisor.start()
        try:
            yield
        finally:
            await hub.close_all(1001, "server shutting down")
            await supervisor.stop()
            await bus.stop()
            await container.close()

    app = FastAPI(
        title="O Caso do Solar Varela",
        version="0.1.0",
        lifespan=lifespan,
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None,
        openapi_url=None if settings.is_production else "/openapi.json",
    )
    app.state.limiter = limiter
    limiter.enabled = settings.env != "test"

    install_error_handlers(app)
    app.middleware("http")(security_headers)
    app.add_middleware(SlowAPIMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH"],
        allow_headers=["Authorization", "Content-Type"],
        max_age=600,
    )

    app.include_router(catalog.router)
    app.include_router(accounts.router)
    app.include_router(matches.router)
    if settings.ws_enabled:
        app.include_router(realtime.router)

    container = make_async_container(
        AppProvider(), RequestProvider(), FastapiProvider(), context={Settings: settings}
    )
    setup_dishka(container, app)
    return app


app = create_app()
