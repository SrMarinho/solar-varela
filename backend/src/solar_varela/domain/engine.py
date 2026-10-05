"""Pure game engine (GDD 9.2).

``execute(state, command) -> (new_state, recorded_events)``; raises ``DomainError``.
Deterministic: randomness comes from ``Random(f"{seed}:{version}")`` and every random
outcome is stored in an event, so ``replay(events)`` rebuilds the exact state.
"""

from __future__ import annotations

import random
from collections.abc import Iterable, Sequence

from solar_varela.domain import commands as cmd
from solar_varela.domain import events as ev
from solar_varela.domain.abilities.rules import AbilityRules
from solar_varela.domain.components import PlayerState
from solar_varela.domain.errors import DomainError, ErrorCode
from solar_varela.domain.evolver import StateEvolver
from solar_varela.domain.state import MatchPhase, MatchState
from solar_varela.domain.systems.abilities import AbilitySystem
from solar_varela.domain.systems.accusation import AccusationSystem
from solar_varela.domain.systems.affordances import AffordanceCalculator, Affordances
from solar_varela.domain.systems.base import Decision, Handler, System
from solar_varela.domain.systems.bots import BotSystem
from solar_varela.domain.systems.lobby import LobbySystem
from solar_varela.domain.systems.movement import MovementRules, MovementSystem
from solar_varela.domain.systems.suggestion import SuggestionRules, SuggestionSystem
from solar_varela.domain.systems.timeout import TimeoutSystem, next_deadline
from solar_varela.domain.systems.turn import TurnSystem

MEMBERSHIP_EXEMPT: tuple[type[cmd.Command], ...] = (
    cmd.CreateMatch,
    cmd.JoinLobby,
    cmd.JoinAsSpectator,
    cmd.TimeoutExpired,
    cmd.TakeOverPlayer,
    cmd.ResumeControl,
)

# What someone watching without a seat may still do.
SPECTATOR_COMMANDS: tuple[type[cmd.Command], ...] = (
    cmd.JoinAsSpectator,
    cmd.LeaveMatch,
    cmd.SetSpectating,
    cmd.PlayAgain,
    cmd.UpdateSettings,
    cmd.AddBot,
    cmd.RemoveBot,
    cmd.StartMatch,
)


class GameEngine:
    def __init__(
        self,
        systems: Sequence[System],
        affordances: AffordanceCalculator,
        evolver: StateEvolver | None = None,
    ) -> None:
        self._evolver = evolver or StateEvolver()
        self._affordances = affordances
        self._handlers: dict[type[cmd.Command], Handler] = {}
        for system in systems:
            for kind, handler in system.handlers().items():
                if kind in self._handlers:
                    raise ValueError(f"duplicate handler for {kind.__name__}")
                self._handlers[kind] = handler

    # -- write side ---------------------------------------------------------
    def execute(
        self, state: MatchState, command: cmd.Command
    ) -> tuple[MatchState, list[ev.RecordedEvent]]:
        handler = self._handlers.get(type(command))
        if handler is None:
            raise DomainError(ErrorCode.UNKNOWN_COMMAND, "Comando desconhecido.")
        if not isinstance(command, MEMBERSHIP_EXEMPT) and not state.is_member(command.player_id):
            raise DomainError(ErrorCode.NOT_IN_MATCH, "Você não está nesta partida.")
        if state.is_spectator(command.player_id) and not isinstance(command, SPECTATOR_COMMANDS):
            raise DomainError(ErrorCode.NOT_IN_MATCH, "Quem assiste não joga.")

        scratch = state.clone()
        rng = random.Random(f"{state.seed}:{state.version}")
        decision = Decision(scratch, command.now, self._evolver, rng)
        self._mark_present(decision, command)
        handler(decision, command)
        return scratch, decision.recorded

    @staticmethod
    def _mark_present(d: Decision, command: cmd.Command) -> None:
        """An away player returns to active by performing any action (GDD 3.9).

        A human acting on a seat a bot took over takes it back first.
        """
        if isinstance(command, MEMBERSHIP_EXEMPT):
            return
        state = d.state
        if (
            not command.by_bot
            and not isinstance(command, cmd.HandOverToBot)
            and BotSystem.under_takeover(state, command.player_id)
        ):
            d.emit(ev.PlayerResumedControl(player_id=command.player_id))
        if isinstance(command, cmd.ReturnFromAway):
            return
        if (
            state.phase is MatchPhase.EM_ANDAMENTO
            and state.has_player(command.player_id)
            and state.status(command.player_id).state is PlayerState.AUSENTE
        ):
            d.emit(ev.PlayerReturned(player_id=command.player_id))

    def replay(self, initial: MatchState, events: Iterable[ev.Event]) -> MatchState:
        state = initial.clone()
        for event in events:
            self._evolver.apply(state, event)
        return state

    # -- read side ----------------------------------------------------------
    def affordances(self, state: MatchState, player_id: str) -> Affordances:
        return self._affordances.for_player(state, player_id)

    @staticmethod
    def next_deadline(state: MatchState) -> float | None:
        return next_deadline(state)


def build_engine() -> GameEngine:
    """Composition root of the domain."""
    movement_rules = MovementRules()
    suggestion_rules = SuggestionRules()
    ability_rules = AbilityRules()
    turns = TurnSystem()
    suggestions = SuggestionSystem(suggestion_rules)
    accusations = AccusationSystem(turns)
    systems: list[System] = [
        turns,
        LobbySystem(turns),
        MovementSystem(movement_rules),
        suggestions,
        accusations,
        TimeoutSystem(turns, suggestions, accusations),
        BotSystem(),
        AbilitySystem(ability_rules),
    ]
    return GameEngine(
        systems, AffordanceCalculator(movement_rules, suggestion_rules, ability_rules)
    )
