"""Account authentication, private profile, history and metrics."""

from __future__ import annotations

from dataclasses import dataclass

import structlog

from solar_varela.application.errors import Conflict, InvalidToken, Unauthorized
from solar_varela.application.ports import (
    AccountRecord,
    Clock,
    EmailSender,
    IdGenerator,
    PasswordHasher,
    TokenService,
    UnitOfWork,
)

ACCESS_TTL = 15 * 60
REFRESH_TTL = 30 * 24 * 60 * 60
VERIFY_TTL = 24 * 60 * 60
RESET_TTL = 60 * 60

log = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class SessionTokens:
    access_token: str
    refresh_token: str
    access_expires_at: float
    refresh_expires_at: float


class AccountAuthenticator:
    def __init__(self, uow: UnitOfWork, tokens: TokenService, clock: Clock) -> None:
        self._uow, self._tokens, self._clock = uow, tokens, clock

    async def required(self, token: str) -> AccountRecord:
        session = await self._uow.account_sessions.by_access_hash(self._tokens.hash(token))
        now = self._clock.now()
        if session is None or session.revoked_at is not None or session.access_expires_at <= now:
            raise Unauthorized()
        account = await self._uow.accounts.by_id(session.account_id)
        if account is None or account.disabled:
            raise Unauthorized()
        return account

    async def optional(self, token: str | None) -> AccountRecord | None:
        return None if token is None else await self.required(token)


class _SessionIssuer:
    def __init__(
        self, uow: UnitOfWork, ids: IdGenerator, tokens: TokenService, clock: Clock
    ) -> None:
        self._uow, self._ids, self._tokens, self._clock = uow, ids, tokens, clock

    async def create(self, account_id: str) -> SessionTokens:
        now = self._clock.now()
        access, access_hash = self._tokens.issue()
        refresh, refresh_hash = self._tokens.issue()
        access_exp, refresh_exp = now + ACCESS_TTL, now + REFRESH_TTL
        await self._uow.account_sessions.add(
            self._ids.new_id(),
            account_id,
            access_hash,
            refresh_hash,
            now,
            access_exp,
            refresh_exp,
        )
        return SessionTokens(access, refresh, access_exp, refresh_exp)


class RegisterAccount:
    def __init__(
        self,
        uow: UnitOfWork,
        ids: IdGenerator,
        tokens: TokenService,
        clock: Clock,
        passwords: PasswordHasher,
        email: EmailSender,
    ) -> None:
        self._uow, self._ids, self._tokens, self._clock = uow, ids, tokens, clock
        self._passwords, self._email = passwords, email

    async def __call__(
        self, email: str, username: str, password: str
    ) -> tuple[AccountRecord, SessionTokens]:
        email = email.strip().casefold()
        username = username.strip()
        if await self._uow.accounts.by_email(email) is not None:
            raise Conflict("E-mail ou apelido já está em uso.")
        if await self._uow.accounts.username_exists(username.casefold()):
            raise Conflict("E-mail ou apelido já está em uso.")
        now = self._clock.now()
        account = await self._uow.accounts.add(
            self._ids.new_id(), email, username, self._passwords.hash(password), now
        )
        session = await _SessionIssuer(
            self._uow, self._ids, self._tokens, self._clock
        ).create(account.account_id)
        verify_token, token_hash = self._tokens.issue()
        await self._uow.account_tokens.replace(
            account.account_id, "verify", token_hash, now, now + VERIFY_TTL
        )
        await self._uow.commit()
        try:
            await self._email.verification(account.email, account.username, verify_token)
        except Exception:
            log.exception("verification_email_failed", account_id=account.account_id)
        return account, session


class LoginAccount:
    def __init__(
        self,
        uow: UnitOfWork,
        ids: IdGenerator,
        tokens: TokenService,
        clock: Clock,
        passwords: PasswordHasher,
    ) -> None:
        self._uow, self._ids, self._tokens, self._clock = uow, ids, tokens, clock
        self._passwords = passwords

    async def __call__(self, email: str, password: str) -> tuple[AccountRecord, SessionTokens]:
        account = await self._uow.accounts.by_email(email.strip().casefold())
        if (
            account is None
            or account.disabled
            or not self._passwords.verify(account.password_hash, password)
        ):
            raise Unauthorized()
        session = await _SessionIssuer(
            self._uow, self._ids, self._tokens, self._clock
        ).create(account.account_id)
        await self._uow.commit()
        return account, session


class RefreshAccountSession:
    def __init__(
        self, uow: UnitOfWork, tokens: TokenService, clock: Clock
    ) -> None:
        self._uow, self._tokens, self._clock = uow, tokens, clock

    async def __call__(self, refresh_token: str) -> tuple[AccountRecord, SessionTokens]:
        session = await self._uow.account_sessions.by_refresh_hash(
            self._tokens.hash(refresh_token)
        )
        now = self._clock.now()
        if session is None or session.revoked_at is not None or session.refresh_expires_at <= now:
            raise Unauthorized()
        if session.refresh_reused:
            await self._uow.account_sessions.revoke(session.session_id, now)
            await self._uow.commit()
            raise Unauthorized()
        account = await self._uow.accounts.by_id(session.account_id)
        if account is None or account.disabled:
            raise Unauthorized()
        access, access_hash = self._tokens.issue()
        refresh, refresh_hash = self._tokens.issue()
        access_exp, refresh_exp = now + ACCESS_TTL, now + REFRESH_TTL
        await self._uow.account_sessions.rotate(
            session.session_id,
            access_hash,
            refresh_hash,
            now,
            access_exp,
            refresh_exp,
        )
        await self._uow.commit()
        return account, SessionTokens(access, refresh, access_exp, refresh_exp)


class LogoutAccount:
    def __init__(self, uow: UnitOfWork, tokens: TokenService, clock: Clock) -> None:
        self._uow, self._tokens, self._clock = uow, tokens, clock

    async def __call__(self, refresh_token: str | None) -> None:
        if refresh_token:
            session = await self._uow.account_sessions.by_refresh_hash(
                self._tokens.hash(refresh_token)
            )
            if session is not None:
                await self._uow.account_sessions.revoke(session.session_id, self._clock.now())
        await self._uow.commit()


class VerifyEmail:
    def __init__(self, uow: UnitOfWork, tokens: TokenService, clock: Clock) -> None:
        self._uow, self._tokens, self._clock = uow, tokens, clock

    async def __call__(self, token: str) -> None:
        now = self._clock.now()
        record = await self._uow.account_tokens.consume(
            self._tokens.hash(token), "verify", now
        )
        if record is None:
            raise InvalidToken()
        await self._uow.accounts.verify_email(record.account_id, now)
        await self._uow.commit()


class ResendVerification:
    def __init__(
        self, uow: UnitOfWork, tokens: TokenService, clock: Clock, email: EmailSender
    ) -> None:
        self._uow, self._tokens, self._clock, self._email = uow, tokens, clock, email

    async def __call__(self, account: AccountRecord) -> None:
        if account.email_verified_at is not None:
            return
        now = self._clock.now()
        token, token_hash = self._tokens.issue()
        await self._uow.account_tokens.replace(
            account.account_id, "verify", token_hash, now, now + VERIFY_TTL
        )
        await self._uow.commit()
        await self._email.verification(account.email, account.username, token)


class ForgotPassword:
    def __init__(
        self, uow: UnitOfWork, tokens: TokenService, clock: Clock, email: EmailSender
    ) -> None:
        self._uow, self._tokens, self._clock, self._email = uow, tokens, clock, email

    async def __call__(self, email: str) -> None:
        account = await self._uow.accounts.by_email(email.strip().casefold())
        if account is None or account.disabled:
            return
        now = self._clock.now()
        token, token_hash = self._tokens.issue()
        await self._uow.account_tokens.replace(
            account.account_id, "reset", token_hash, now, now + RESET_TTL
        )
        await self._uow.commit()
        try:
            await self._email.password_reset(account.email, account.username, token)
        except Exception:
            log.exception("password_reset_email_failed", account_id=account.account_id)


class ResetPassword:
    def __init__(
        self, uow: UnitOfWork, tokens: TokenService, clock: Clock, passwords: PasswordHasher
    ) -> None:
        self._uow, self._tokens, self._clock, self._passwords = uow, tokens, clock, passwords

    async def __call__(self, token: str, password: str) -> None:
        now = self._clock.now()
        record = await self._uow.account_tokens.consume(
            self._tokens.hash(token), "reset", now
        )
        if record is None:
            raise InvalidToken()
        await self._uow.accounts.set_password(
            record.account_id, self._passwords.hash(password), now
        )
        await self._uow.account_sessions.revoke_all(record.account_id, now)
        await self._uow.commit()


class RenameAccount:
    def __init__(self, uow: UnitOfWork, clock: Clock) -> None:
        self._uow, self._clock = uow, clock

    async def __call__(self, account: AccountRecord, username: str) -> AccountRecord:
        username = username.strip()
        if await self._uow.accounts.username_exists(
            username.casefold(), except_id=account.account_id
        ):
            raise Conflict("Apelido já está em uso.")
        renamed = await self._uow.accounts.rename(
            account.account_id, username, self._clock.now()
        )
        await self._uow.commit()
        return renamed
