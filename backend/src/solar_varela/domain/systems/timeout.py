"""Deadlines (GDD 3.9). The engine has no clock: the application issues
``TimeoutExpired(now)`` whenever ``next_deadline(state) <= now``."""

from __future__ import annotations

from collections.abc import Mapping

from solar_varela.domain import commands as cmd
from solar_varela.domain import events as ev
from solar_varela.domain.catalog import AFK_TIMEOUTS, LOBBY_TIMEOUT_SECONDS
from solar_varela.domain.components import PlayerState
from solar_varela.domain.errors import ErrorCode
from solar_varela.domain.state import MatchPhase, MatchState, TurnState
from solar_varela.domain.systems.accusation import AccusationSystem
from solar_varela.domain.systems.base import Decision, Handler, System, fail
from solar_varela.domain.systems.suggestion import SuggestionSystem
from solar_varela.domain.systems.turn import TurnSystem

MAX_CASCADE = 16


def next_deadline(state: MatchState) -> float | None:
    """Earliest deadline that can currently fire."""
    if state.phase is MatchPhase.LOBBY:
        return state.created_at + LOBBY_TIMEOUT_SECONDS
    if state.phase is not MatchPhase.EM_ANDAMENTO or state.turn is None:
        return None
    if state.refutation is not None:
        return state.refutation.deadline
    if state.turn.state is TurnState.ACUSANDO:
        return state.turn.accusation_deadline
    return state.turn.deadline


class TimeoutSystem(System):
    def __init__(
        self, turns: TurnSystem, suggestions: SuggestionSystem, accusations: AccusationSystem
    ) -> None:
        self._turns = turns
        self._suggestions = suggestions
        self._accusations = accusations

    def handlers(self) -> Mapping[type[cmd.Command], Handler]:
        return {cmd.TimeoutExpired: self._expire}

    def _expire(self, d: Decision, c: cmd.TimeoutExpired) -> None:
        fired = False
        for _ in range(MAX_CASCADE):
            deadline = next_deadline(d.state)
            if deadline is None or deadline > d.now:
                break
            self._fire(d)
            fired = True
        if not fired:
            raise fail(ErrorCode.NOTHING_TO_TIME_OUT, "Nenhum prazo expirado.")

    def _fire(self, d: Decision) -> None:
        state = d.state
        if state.phase is MatchPhase.LOBBY:
            d.emit(ev.MatchClosed(reason="lobby_timeout"))
            return
        if state.refutation is not None:
            self._suggestions.auto_reveal(d)
            return
        turn = state.turn
        assert turn is not None
        if turn.state is TurnState.ACUSANDO:
            self._accusations.cancel_by_timeout(d)
            return
        player = turn.active_player_id
        consecutive = state.status(player).consecutive_timeouts + 1
        d.emit(ev.TurnTimedOut(player_id=player, consecutive=consecutive))
        if consecutive >= AFK_TIMEOUTS and state.status(player).state is PlayerState.ATIVO:
            d.emit(ev.PlayerWentAway(player_id=player))
        self._turns.end_turn(d, "timeout")
