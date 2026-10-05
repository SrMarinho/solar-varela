"""Plays bot seats (and seats a bot took over) on the server.

Hooked into ``MatchSupervisor``: after every committed change it looks for seats the
server controls that are expected to act, waits a short "thinking" delay so people can
follow the game, then decides from that seat's own ``PlayerView`` and runs the command
through the same engine path as ``SubmitCommand`` (row lock, lazy timeouts, save).
"""

from __future__ import annotations

import dataclasses
import random
from collections.abc import Callable

import structlog

from solar_varela.application import client_commands as cc
from solar_varela.application.bots.brain import BotBrain, BotCommand, brain_for
from solar_varela.application.ports import (
    MAX_EVENTS_PER_READ,
    Clock,
    UnitOfWork,
    UnitOfWorkFactory,
)
from solar_varela.application.projection.projector import CONNECTED_WINDOW_SECONDS, Projector
from solar_varela.application.projection.view import EventView
from solar_varela.application.realtime.supervisor import MatchSupervisor
from solar_varela.application.use_cases.common import TimeoutGuard, ViewAssembler
from solar_varela.domain import commands as dc
from solar_varela.domain.catalog import RECONNECT_GRACE_SECONDS
from solar_varela.domain.engine import GameEngine
from solar_varela.domain.errors import DomainError
from solar_varela.domain.state import MatchPhase, MatchState

log = structlog.get_logger(__name__)

THINK_SECONDS = (0.8, 2.0)
LOBBY_THINK_SECONDS = (0.2, 0.6)
PRESENCE_CHECK_SECONDS = 15.0


class BotRunner:
    def __init__(
        self,
        uows: UnitOfWorkFactory,
        engine: GameEngine,
        projector: Projector,
        clock: Clock,
        supervisor: MatchSupervisor,
        brains: Callable[[str], BotBrain] = brain_for,
        think_seconds: tuple[float, float] = THINK_SECONDS,
        rng: random.Random | None = None,
    ) -> None:
        self._uows = uows
        self._engine = engine
        self._projector = projector
        self._clock = clock
        self._supervisor = supervisor
        self._make_brain = brains
        self._think = think_seconds
        self._rng = rng or random.Random()
        self._brains: dict[tuple[str, str], BotBrain] = {}
        self._scheduled: dict[tuple[str, str], int] = {}
        self._presence_checks: set[str] = set()

    # -- MatchHook ----------------------------------------------------------------
    async def after_refresh(self, state: MatchState) -> None:
        if state.phase is MatchPhase.EM_ANDAMENTO and state.settings.bot_on_disconnect:
            await self._check_presence(state)
        for seat in self.seats_to_act(state):
            self._schedule(state, seat)

    async def after_finish(self, state: MatchState) -> None:
        return None

    def forget(self, match_id: str) -> None:
        for key in [k for k in self._brains if k[0] == match_id]:
            del self._brains[key]
        for key in [k for k in self._scheduled if k[0] == match_id]:
            del self._scheduled[key]
        self._presence_checks.discard(match_id)

    # -- who must act ------------------------------------------------------------------
    @staticmethod
    def seats_to_act(state: MatchState) -> list[str]:
        seats: list[str] = []
        for info in state.players():
            pid = info.player_id
            if state.bot_of(pid) is None:
                continue
            if state.phase is MatchPhase.LOBBY:
                if not state.lobby_seat(pid).ready:
                    seats.append(pid)
                continue
            if state.phase is not MatchPhase.EM_ANDAMENTO:
                continue
            refuting = state.refutation is not None and state.refutation.refuter_id == pid
            playing = state.turn is not None and state.turn.active_player_id == pid
            if refuting or playing:
                seats.append(pid)
        return seats

    def _schedule(self, state: MatchState, seat: str) -> None:
        key = (state.match_id, seat)
        if self._scheduled.get(key) == state.version:
            return
        self._scheduled[key] = state.version
        low, high = LOBBY_THINK_SECONDS if state.phase is MatchPhase.LOBBY else self._think
        delay = self._rng.uniform(low, high)
        version = state.version
        self._supervisor.call_later(delay, lambda: self.act(state.match_id, seat, version))

    # -- acting ------------------------------------------------------------------------
    async def act(self, match_id: str, seat: str, version: int) -> bool:
        """Play one command for ``seat`` if the match is still at ``version``."""
        now = self._clock.now()
        async with self._uows() as uow:
            state = await uow.matches.get_for_update(match_id)
            if state is None:
                return False
            state = await TimeoutGuard(uow, self._engine).apply_locked(state, now)
            if state.version != version or state.bot_of(seat) is None:
                await uow.commit()  # keep a fired timeout; its notify reschedules
                return False
            command = await self._decide(uow, state, seat)
            if command is None:
                await uow.commit()
                return False
            for attempt in (command, self._fallback(state, seat)):
                if attempt is None:
                    continue
                domain = dataclasses.replace(attempt.to_domain(seat, now), by_bot=True)
                try:
                    new_state, events = self._engine.execute(state, domain)
                except DomainError as error:
                    log.warning("bot_command_rejected", match_id=match_id, code=error.code)
                    continue
                await uow.matches.save(new_state, events)
                await uow.commit()
                return True
            await uow.commit()
            return False

    async def _decide(self, uow: UnitOfWork, state: MatchState, seat: str) -> BotCommand | None:
        key = (state.match_id, seat)
        brain = self._brains.get(key)
        if brain is None:
            control = state.bot_of(seat)
            difficulty = control.difficulty.value if control is not None else "normal"
            brain = self._brains[key] = self._make_brain(difficulty)
        views = ViewAssembler(uow, self._projector, self._clock)
        view = await views.view(state, seat)
        events = await self._visible_events(uow, state, seat)
        try:
            return brain.decide(view, events)
        except Exception:
            log.exception("bot_brain_failed", match_id=state.match_id)
            return self._fallback(state, seat)

    async def _visible_events(
        self, uow: UnitOfWork, state: MatchState, seat: str
    ) -> list[EventView]:
        """Every event this seat may see, from the start (the bot's memory)."""
        records = []
        since = state.round_start_version
        while True:
            chunk = await uow.matches.events_since(state.match_id, since)
            records.extend(chunk)
            if len(chunk) < MAX_EVENTS_PER_READ:
                break
            since = chunk[-1].version
        return self._projector.events(state, records, seat)

    def _fallback(self, state: MatchState, seat: str) -> BotCommand | None:
        """Safe move so a confused bot never blocks the table."""
        refutation = state.refutation
        if refutation is not None and refutation.refuter_id == seat and refutation.options:
            return cc.ShowCardIn(type="ShowCard", card_id=refutation.options[0])
        if state.phase is MatchPhase.LOBBY:
            return cc.SetReadyIn(type="SetReady", ready=True)
        affordances = self._engine.affordances(state, seat)
        if affordances.can_cancel_accusation:
            return cc.CancelAccusationIn(type="CancelAccusation")
        if affordances.can_end_turn:
            return cc.EndTurnIn(type="EndTurn")
        if affordances.can_roll:
            return cc.RollDiceIn(type="RollDice")
        return None

    # -- bot_on_disconnect -------------------------------------------------------------
    async def _check_presence(self, state: MatchState) -> None:
        now = self._clock.now()
        async with self._uows() as uow:
            records = await uow.players.list_for_match(state.match_id)
        last_seen = {r.player_id: r.last_seen for r in records}
        for info in state.humans():
            pid = info.player_id
            if pid not in last_seen or not state.is_active_participant(pid):
                continue
            idle = now - last_seen[pid]
            control = state.bot_of(pid)
            if control is None and idle > RECONNECT_GRACE_SECONDS:
                await self._system(state.match_id, dc.TakeOverPlayer(now=now, target_id=pid))
            elif (
                control is not None
                and control.takeover
                and not control.voluntary
                and idle <= CONNECTED_WINDOW_SECONDS
            ):
                await self._system(state.match_id, dc.ResumeControl(now=now, target_id=pid))
        if state.match_id not in self._presence_checks:
            self._presence_checks.add(state.match_id)
            self._supervisor.call_later(
                PRESENCE_CHECK_SECONDS, lambda: self._recheck(state.match_id)
            )

    async def _recheck(self, match_id: str) -> None:
        self._presence_checks.discard(match_id)
        await self._supervisor.refresh(match_id)

    async def _system(self, match_id: str, command: dc.Command) -> None:
        async with self._uows() as uow:
            state = await uow.matches.get_for_update(match_id)
            if state is None:
                return
            try:
                new_state, events = self._engine.execute(state, command)
            except DomainError:
                await uow.commit()
                return
            await uow.matches.save(new_state, events)
            await uow.commit()


__all__ = ["BotRunner"]
