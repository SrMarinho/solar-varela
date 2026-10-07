"""Composition root: dishka providers wiring ports to adapters."""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path

from dishka import Provider, Scope, from_context, provide
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from solar_varela.application.analysis.live import MatchArchiver
from solar_varela.application.bots.runner import BotRunner
from solar_varela.application.ports import (
    ChangeBus,
    Clock,
    EmailSender,
    IdGenerator,
    Notifier,
    PasswordHasher,
    TokenService,
    UnitOfWork,
    UnitOfWorkFactory,
)
from solar_varela.application.projection.projector import Projector
from solar_varela.application.realtime.hub import RealtimeHub
from solar_varela.application.realtime.supervisor import MatchSupervisor
from solar_varela.application.use_cases.accounts import (
    AccountAuthenticator,
    ForgotPassword,
    LoginAccount,
    LogoutAccount,
    RefreshAccountSession,
    RegisterAccount,
    RenameAccount,
    ResendVerification,
    ResetPassword,
    VerifyEmail,
)
from solar_varela.application.use_cases.common import Authenticator, TimeoutGuard, ViewAssembler
from solar_varela.application.use_cases.matches import (
    CreateMatch,
    GetView,
    JoinMatch,
    SubmitCommand,
)
from solar_varela.application.use_cases.notebook import GetNotebook, SaveNotebook
from solar_varela.application.use_cases.report import GetMatchReport
from solar_varela.domain.engine import GameEngine, build_engine
from solar_varela.infrastructure.db.repositories import SqlUnitOfWork, SqlUnitOfWorkFactory
from solar_varela.infrastructure.db.session import make_engine, make_session_factory
from solar_varela.infrastructure.realtime.bus import (
    InMemoryChangeBus,
    PostgresChangeBus,
    asyncpg_dsn,
)
from solar_varela.infrastructure.services import (
    Argon2PasswordHasher,
    SecureIdGenerator,
    Sha256TokenService,
    SmtpEmailSender,
    SystemClock,
)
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
    passwords = provide(Argon2PasswordHasher, scope=Scope.APP, provides=PasswordHasher)

    @provide(scope=Scope.APP)
    def email_sender(self, settings: Settings) -> EmailSender:
        return SmtpEmailSender(settings)

    # -- realtime (adapters chosen by settings) --------------------------------------
    @provide(scope=Scope.APP)
    def change_bus(self, settings: Settings, engine: AsyncEngine) -> ChangeBus:
        if settings.notifier == "memory":
            return InMemoryChangeBus()
        return PostgresChangeBus(engine, asyncpg_dsn(settings.database_url))

    @provide(scope=Scope.APP)
    def notifier(self, bus: ChangeBus) -> Notifier:
        return bus

    @provide(scope=Scope.APP)
    def uow_factory(
        self, factory: async_sessionmaker[AsyncSession], notifier: Notifier
    ) -> UnitOfWorkFactory:
        return SqlUnitOfWorkFactory(factory, notifier)

    @provide(scope=Scope.APP)
    def hub(self, settings: Settings) -> RealtimeHub:
        return RealtimeHub(settings.ws_max_connections)

    supervisor = provide(MatchSupervisor, scope=Scope.APP)

    @provide(scope=Scope.APP)
    def bots(
        self,
        settings: Settings,
        uows: UnitOfWorkFactory,
        engine: GameEngine,
        projector: Projector,
        clock: Clock,
        supervisor: MatchSupervisor,
    ) -> BotRunner:
        return BotRunner(
            uows, engine, projector, clock, supervisor, think_seconds=settings.bot_think_seconds
        )

    @provide(scope=Scope.APP)
    def archiver(self, settings: Settings, uows: UnitOfWorkFactory) -> MatchArchiver:
        return MatchArchiver(uows, Path(settings.archive_dir) if settings.archive_dir else None)


class RequestProvider(Provider):
    scope = Scope.REQUEST

    @provide
    async def session(
        self, factory: async_sessionmaker[AsyncSession]
    ) -> AsyncIterator[AsyncSession]:
        async with factory() as session:
            yield session

    @provide
    def uow(self, session: AsyncSession, notifier: Notifier) -> UnitOfWork:
        return SqlUnitOfWork(session, notifier)

    authenticator = provide(Authenticator)
    account_authenticator = provide(AccountAuthenticator)
    timeouts = provide(TimeoutGuard)
    views = provide(ViewAssembler)
    create_match = provide(CreateMatch)
    join_match = provide(JoinMatch)
    submit_command = provide(SubmitCommand)
    get_view = provide(GetView)
    get_notebook = provide(GetNotebook)
    save_notebook = provide(SaveNotebook)
    get_report = provide(GetMatchReport)
    register_account = provide(RegisterAccount)
    login_account = provide(LoginAccount)
    refresh_account = provide(RefreshAccountSession)
    logout_account = provide(LogoutAccount)
    verify_email = provide(VerifyEmail)
    resend_verification = provide(ResendVerification)
    forgot_password = provide(ForgotPassword)
    reset_password = provide(ResetPassword)
    rename_account = provide(RenameAccount)
