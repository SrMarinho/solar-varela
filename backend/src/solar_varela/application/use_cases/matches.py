"""Match use cases: create, join, submit command, poll view."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from solar_varela.application.client_commands import CommandEnvelope
from solar_varela.application.errors import Conflict, NotFound
from solar_varela.application.ports import Clock, IdGenerator, TokenService, UnitOfWork
from solar_varela.application.projection.view import ViewUpdate
from solar_varela.application.use_cases.common import (
    TOUCH_INTERVAL_SECONDS,
    Authenticator,
    TimeoutGuard,
    ViewAssembler,
)
from solar_varela.domain import commands as dc
from solar_varela.domain.engine import GameEngine
from solar_varela.domain.errors import DomainError, ErrorCode
from solar_varela.domain.state import MatchState

MAX_CODE_ATTEMPTS = 10


@dataclass(frozen=True, slots=True)
class Credentials:
    match_id: str
    code: str
    player_id: str
    token: str


class CreateMatch:
    def __init__(
        self,
        uow: UnitOfWork,
        engine: GameEngine,
        clock: Clock,
        ids: IdGenerator,
        tokens: TokenService,
    ) -> None:
        self._uow, self._engine, self._clock, self._ids, self._tokens = (
            uow,
            engine,
            clock,
            ids,
            tokens,
        )

    async def __call__(
        self, name: str, settings: dict[str, Any], *, account_id: str | None = None
    ) -> Credentials:
        now = self._clock.now()
        match_id, player_id = self._ids.new_id(), self._ids.new_id()
        code = await self._unique_code()
        state = MatchState(match_id=match_id, seed=self._ids.new_seed(), created_at=now)
        state, events = self._engine.execute(
            state, dc.CreateMatch(player_id=player_id, now=now, name=name, settings=settings)
        )
        token, token_hash = self._tokens.issue()
        await self._uow.matches.add(state, code, events)
        await self._uow.players.add(player_id, match_id, token_hash, now, account_id)
        await self._uow.commit()
        return Credentials(match_id=match_id, code=code, player_id=player_id, token=token)

    async def _unique_code(self) -> str:
        for _ in range(MAX_CODE_ATTEMPTS):
            code = self._ids.new_code()
            if not await self._uow.matches.code_exists(code):
                return code
        raise RuntimeError("could not allocate a match code")


class JoinMatch:
    def __init__(
        self,
        uow: UnitOfWork,
        engine: GameEngine,
        clock: Clock,
        ids: IdGenerator,
        tokens: TokenService,
    ) -> None:
        self._uow, self._engine, self._clock, self._ids, self._tokens = (
            uow,
            engine,
            clock,
            ids,
            tokens,
        )

    async def __call__(
        self,
        code: str,
        name: str,
        *,
        spectator: bool = False,
        account_id: str | None = None,
    ) -> Credentials:
        now = self._clock.now()
        match_id = await self._uow.matches.id_by_code(code.upper())
        if match_id is None:
            raise NotFound()
        state = await self._uow.matches.get_for_update(match_id)
        if state is None:
            raise NotFound()
        if account_id is not None and await self._uow.players.account_in_match(
            account_id, match_id
        ):
            raise Conflict("Sua conta já está nesta partida.")
        player_id = self._ids.new_id()
        join: dc.Command = (
            dc.JoinAsSpectator(player_id=player_id, now=now, name=name)
            if spectator
            else dc.JoinLobby(player_id=player_id, now=now, name=name)
        )
        state, events = self._engine.execute(state, join)
        token, token_hash = self._tokens.issue()
        await self._uow.matches.save(state, events)
        await self._uow.players.add(player_id, match_id, token_hash, now, account_id)
        await self._uow.commit()
        return Credentials(match_id=match_id, code=code.upper(), player_id=player_id, token=token)


class SubmitCommand:
    def __init__(
        self,
        uow: UnitOfWork,
        engine: GameEngine,
        clock: Clock,
        auth: Authenticator,
        timeouts: TimeoutGuard,
        views: ViewAssembler,
    ) -> None:
        self._uow = uow
        self._engine = engine
        self._clock = clock
        self._auth = auth
        self._timeouts = timeouts
        self._views = views

    async def __call__(
        self, token: str, match_id: str, envelope: CommandEnvelope, since: int
    ) -> ViewUpdate | None:
        player = await self._auth.player_for(token, match_id)
        now = self._clock.now()
        state = await self._uow.matches.get_for_update(match_id)
        if state is None:
            raise NotFound()
        state = await self._timeouts.apply_locked(state, now)

        if envelope.client_seq <= player.last_client_seq:
            # Duplicate delivery (retry): idempotent, return the current view.
            await self._uow.commit()
            return await self._views.update(state, player.player_id, since)
        if envelope.expected_version is not None and envelope.expected_version != state.version:
            await self._uow.commit()
            raise DomainError(ErrorCode.STALE_VERSION, "A partida mudou; atualize e tente de novo.")

        command = envelope.command.to_domain(player.player_id, now)
        try:
            state, events = self._engine.execute(state, command)
        except DomainError:
            await self._uow.commit()  # keep a fired timeout, if any
            raise
        await self._uow.matches.save(state, events)
        await self._uow.players.set_client_seq(player.player_id, envelope.client_seq)
        if isinstance(command, dc.PlayAgain):
            for member in state.humans():
                await self._uow.notebooks.save(member.player_id, {}, now)
        await self._uow.players.touch(player.player_id, now)
        if isinstance(command, dc.LeaveMatch):
            # Leaving revokes the credentials; there is no view left to return.
            await self._uow.players.remove(player.player_id)
            await self._uow.commit()
            return None
        await self._uow.commit()
        return await self._views.update(state, player.player_id, since)


class GetView:
    def __init__(
        self,
        uow: UnitOfWork,
        clock: Clock,
        auth: Authenticator,
        timeouts: TimeoutGuard,
        views: ViewAssembler,
    ) -> None:
        self._uow = uow
        self._clock = clock
        self._auth = auth
        self._timeouts = timeouts
        self._views = views

    async def __call__(self, token: str, match_id: str, since: int) -> ViewUpdate | None:
        player = await self._auth.player_for(token, match_id)
        now = self._clock.now()
        state = await self._timeouts.load_fresh(match_id, now)
        if now - player.last_seen >= TOUCH_INTERVAL_SECONDS:
            await self._uow.players.touch(player.player_id, now)
            await self._uow.commit()
        if since == state.version:
            return None
        return await self._views.update(state, player.player_id, since)
