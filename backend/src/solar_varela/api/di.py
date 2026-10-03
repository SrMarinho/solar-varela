"""Composition root: dishka providers wiring ports to adapters."""

from __future__ import annotations

from collections.abc import AsyncIterator

from dishka import Provider, Scope, from_context, provide
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from solar_varela.application.ports import Clock, IdGenerator, TokenService, UnitOfWork
from solar_varela.application.projection.projector import Projector
from solar_varela.application.use_cases.common import Authenticator, TimeoutGuard, ViewAssembler
from solar_varela.application.use_cases.matches import (
    CreateMatch,
    GetView,
    JoinMatch,
    SubmitCommand,
)
from solar_varela.application.use_cases.notebook import GetNotebook, SaveNotebook
from solar_varela.domain.engine import GameEngine, build_engine
from solar_varela.infrastructure.db.repositories import SqlUnitOfWork
from solar_varela.infrastructure.db.session import make_engine, make_session_factory
from solar_varela.infrastructure.services import SecureIdGenerator, Sha256TokenService, SystemClock
from solar_varela.infrastructure.settings import Settings


class AppProvider(Provider):
    settings = from_context(provides=Settings, scope=Scope.APP)

    @provide(scope=Scope.APP)
    async def db_engine(self, settings: Settings) -> AsyncIterator[AsyncEngine]:
        engine = make_engine(settings)
        yield engine
        await engine.dispose()

    @provide(scope=Scope.APP)
    def session_factory(self, engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
        return make_session_factory(engine)

    @provide(scope=Scope.APP)
    def game_engine(self) -> GameEngine:
        return build_engine()

    @provide(scope=Scope.APP)
    def projector(self, engine: GameEngine) -> Projector:
        return Projector(engine)

    clock = provide(SystemClock, scope=Scope.APP, provides=Clock)
    ids = provide(SecureIdGenerator, scope=Scope.APP, provides=IdGenerator)
    tokens = provide(Sha256TokenService, scope=Scope.APP, provides=TokenService)


class RequestProvider(Provider):
    scope = Scope.REQUEST

    @provide
    async def session(
        self, factory: async_sessionmaker[AsyncSession]
    ) -> AsyncIterator[AsyncSession]:
        async with factory() as session:
            yield session

    @provide
    def uow(self, session: AsyncSession) -> UnitOfWork:
        return SqlUnitOfWork(session)

    authenticator = provide(Authenticator)
    timeouts = provide(TimeoutGuard)
    views = provide(ViewAssembler)
    create_match = provide(CreateMatch)
    join_match = provide(JoinMatch)
    submit_command = provide(SubmitCommand)
    get_view = provide(GetView)
    get_notebook = provide(GetNotebook)
    save_notebook = provide(SaveNotebook)
