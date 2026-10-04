"""Services shared by use cases: authentication, lazy timeouts and view assembly."""

from __future__ import annotations

from solar_varela.application.errors import NotFound, Unauthorized
from solar_varela.application.ports import Clock, PlayerRecord, TokenService, UnitOfWork
from solar_varela.application.projection.projector import Projector
from solar_varela.application.projection.view import PlayerView, ViewUpdate
from solar_varela.domain.commands import TimeoutExpired
from solar_varela.domain.engine import GameEngine
from solar_varela.domain.state import MatchState

TOUCH_INTERVAL_SECONDS = 5


class Authenticator:
    def __init__(self, uow: UnitOfWork, tokens: TokenService) -> None:
        self._uow = uow
        self._tokens = tokens

    async def player_for(self, token: str, match_id: str) -> PlayerRecord:
        record = await self._uow.players.by_token_hash(self._tokens.hash(token))
        # Same error for "bad token" and "other match": do not reveal which matches exist.
        if record is None or record.match_id != match_id:
            raise Unauthorized()
        return record


class TimeoutGuard:
    """Fires expired deadlines lazily (the polling clients drive the clock)."""

    def __init__(self, uow: UnitOfWork, engine: GameEngine) -> None:
        self._uow = uow
        self._engine = engine

    @staticmethod
    def is_due(engine: GameEngine, state: MatchState, now: float) -> bool:
        deadline = engine.next_deadline(state)
        return deadline is not None and deadline <= now

    async def apply_locked(self, state: MatchState, now: float) -> MatchState:
        """Call with the match row locked. Returns the (possibly) advanced state."""
        if not self.is_due(self._engine, state, now):
            return state
        new_state, events = self._engine.execute(state, TimeoutExpired(now=now))
        await self._uow.matches.save(new_state, events)
        return new_state

    async def load_fresh(self, match_id: str, now: float) -> MatchState:
        state = await self._uow.matches.get(match_id)
        if state is None:
            raise NotFound()
        if self.is_due(self._engine, state, now):
            locked = await self._uow.matches.get_for_update(match_id)
            if locked is None:
                raise NotFound()
            state = await self.apply_locked(locked, now)
            await self._uow.commit()
        return state


class ViewAssembler:
    def __init__(self, uow: UnitOfWork, projector: Projector, clock: Clock) -> None:
        self._uow = uow
        self._projector = projector
        self._clock = clock

    async def view(self, state: MatchState, player_id: str) -> PlayerView:
        players = await self._uow.players.list_for_match(state.match_id)
        last_seen = {p.player_id: p.last_seen for p in players}
        code = await self._uow.matches.code_of(state.match_id)
        return self._projector.view(state, player_id, code, self._clock.now(), last_seen)

    async def update(self, state: MatchState, player_id: str, since: int) -> ViewUpdate:
        view = await self.view(state, player_id)
        records = await self._uow.matches.events_since(
            state.match_id, max(since, state.round_start_version - 1)
        )
        events = self._projector.events(state, records, player_id)
        return ViewUpdate(view=view, events=events)
