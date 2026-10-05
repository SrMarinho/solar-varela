"""Shared building blocks for systems: the decision context, the System contract and guards."""

from __future__ import annotations

import random
from abc import ABC, abstractmethod
from collections.abc import Callable, Mapping
from typing import Any

from solar_varela.domain.commands import Command
from solar_varela.domain.errors import DomainError, ErrorCode
from solar_varela.domain.events import Event, RecordedEvent
from solar_varela.domain.evolver import StateEvolver
from solar_varela.domain.state import MatchPhase, MatchState, TurnInfo, TurnState

Handler = Callable[["Decision", Any], None]


class Decision:
    """Scratch space for one command: every emitted event is applied immediately,
    so later rules see the up-to-date state (e.g. refutation after a suggestion)."""

    def __init__(
        self, state: MatchState, now: float, evolver: StateEvolver, rng: random.Random
    ) -> None:
        self.state = state
        self.now = now
        self.rng = rng
        self._evolver = evolver
        self.recorded: list[RecordedEvent] = []

    def emit(self, *events: Event) -> None:
        for event in events:
            self._evolver.apply(self.state, event)
            self.recorded.append(RecordedEvent(self.state.version, self.now, event))


class System(ABC):
    """A rule set that owns a group of commands (SRP). The engine discovers handlers
    through ``handlers()``, so adding a command never touches the engine (OCP)."""

    @abstractmethod
    def handlers(self) -> Mapping[type[Command], Handler]: ...


# -- guards -------------------------------------------------------------------
def fail(code: ErrorCode, reason: str) -> DomainError:
    return DomainError(code, reason)


def require_phase(state: MatchState, *phases: MatchPhase) -> None:
    if state.phase not in phases:
        if state.phase is MatchPhase.LOBBY:
            raise fail(ErrorCode.MATCH_NOT_RUNNING, "A partida ainda não começou.")
        if MatchPhase.LOBBY in phases:
            raise fail(ErrorCode.MATCH_STARTED, "A partida já começou.")
        raise fail(ErrorCode.MATCH_NOT_RUNNING, "A partida não está em andamento.")


def require_member(state: MatchState, player_id: str) -> None:
    if not state.has_player(player_id):
        raise fail(ErrorCode.NOT_IN_MATCH, "Você não está nesta partida.")


def require_host_member(state: MatchState, player_id: str) -> None:
    """Room management: the host, seated or watching."""
    if not state.is_member(player_id):
        raise fail(ErrorCode.NOT_IN_MATCH, "Você não está nesta partida.")
    require_host(state, player_id)


def require_active_turn(state: MatchState, player_id: str) -> TurnInfo:
    require_phase(state, MatchPhase.EM_ANDAMENTO)
    turn = state.turn
    if turn is None or turn.active_player_id != player_id:
        raise fail(ErrorCode.NOT_YOUR_TURN, "Não é a sua vez.")
    return turn


def require_turn_state(turn: TurnInfo, *states: TurnState) -> None:
    if (
        turn.state is TurnState.AGUARDANDO_REFUTACAO
        and TurnState.AGUARDANDO_REFUTACAO not in states
    ):
        raise fail(ErrorCode.REFUTATION_PENDING, "Aguardando refutação.")
    if turn.state not in states:
        raise fail(ErrorCode.INVALID_PHASE, "Ação indisponível neste momento do turno.")


def require_host(state: MatchState, player_id: str) -> None:
    if state.host_id != player_id:
        raise fail(ErrorCode.NOT_HOST, "Apenas o anfitrião pode fazer isso.")
