"""Affordances: which actions a player may take right now, with a reason when denied
(GDD 7.2, 7.4). The UI renders these; it never re-implements the rules."""

from __future__ import annotations

from dataclasses import dataclass, field

from solar_varela.domain.abilities import armed
from solar_varela.domain.abilities.catalog import ABILITIES_BY_ID
from solar_varela.domain.abilities.rules import AbilityRules
from solar_varela.domain.board import Pos, room_of
from solar_varela.domain.catalog import MAX_PLAYERS, MIN_PLAYERS
from solar_varela.domain.components import PlayerState
from solar_varela.domain.state import MatchPhase, MatchState, TurnState
from solar_varela.domain.systems.accusation import OPEN_ACCUSATION_STATES
from solar_varela.domain.systems.bots import BotSystem
from solar_varela.domain.systems.movement import MovementRules
from solar_varela.domain.systems.suggestion import SuggestionRules
from solar_varela.domain.systems.turn import END_TURN_STATES


@dataclass(slots=True)
class ShowCardRequest:
    options: tuple[str, ...]
    deadline: float


@dataclass(slots=True)
class AbilityOption:
    ability_id: str
    usable: bool
    reason: str | None
    cost: int
    ready_in: int
    uses_left: int | None


@dataclass(slots=True)
class Affordances:
    can_roll: bool = False
    can_use_passage: str | None = None
    can_stay: bool = False
    reachable: dict[Pos, tuple[Pos, ...]] | None = None
    can_suggest: bool = False
    suggestion_room: str | None = None
    can_accuse: bool = False
    can_cancel_accusation: bool = False
    can_confirm_accusation: bool = False
    can_end_turn: bool = False
    must_show_card: ShowCardRequest | None = None
    can_return_from_away: bool = False
    can_hand_over_to_bot: bool = False
    can_pick_suspect: bool = False
    can_set_ready: bool = False
    can_update_settings: bool = False
    can_start: bool = False
    # "Habilidades" mode: the viewer's abilities, and the three to choose from at the start.
    abilities: list[AbilityOption] = field(default_factory=list)
    ability_offer: tuple[str, ...] | None = None
    reasons: dict[str, str] = field(default_factory=dict)


class AffordanceCalculator:
    def __init__(
        self, movement: MovementRules, suggestion: SuggestionRules, abilities: AbilityRules
    ) -> None:
        self._movement = movement
        self._suggestion = suggestion
        self._abilities = abilities

    def for_player(self, state: MatchState, player_id: str) -> Affordances:
        a = Affordances()
        if state.is_spectator(player_id):
            if state.phase is MatchPhase.LOBBY and state.host_id == player_id:
                a.can_update_settings = True
                self._can_start(state, a)
            return a
        if not state.has_player(player_id):
            return a
        if state.phase is MatchPhase.LOBBY:
            self._lobby(state, player_id, a)
        elif state.phase is MatchPhase.EM_ANDAMENTO:
            self._running(state, player_id, a)
        return a

    # ----------------------------------------------------------------------
    @staticmethod
    def _lobby(state: MatchState, player_id: str, a: Affordances) -> None:
        a.can_pick_suspect = True
        has_suspect = state.lobby_seat(player_id).suspect_id is not None
        a.can_set_ready = has_suspect
        if not has_suspect:
            a.reasons["ready"] = "Escolha um suspeito antes."
        is_host = state.host_id == player_id
        a.can_update_settings = is_host
        if not is_host:
            a.reasons["start"] = "Apenas o anfitrião pode iniciar."
            return
        AffordanceCalculator._can_start(state, a)

    @staticmethod
    def _can_start(state: MatchState, a: Affordances) -> None:
        players = state.players()
        if not MIN_PLAYERS <= len(players) <= MAX_PLAYERS:
            a.reasons["start"] = f"Aguardando jogadores ({len(players)}/{MIN_PLAYERS} mínimo)."
        elif not all(state.lobby_seat(p.player_id).ready for p in players):
            a.reasons["start"] = "Aguardando todos ficarem prontos."
        else:
            a.can_start = True

    def _running(self, state: MatchState, player_id: str, a: Affordances) -> None:
        status = state.status(player_id)
        bot = state.bot_of(player_id)
        a.can_return_from_away = status.state is PlayerState.AUSENTE or (
            bot is not None and bot.takeover
        )
        a.can_hand_over_to_bot = BotSystem.can_hand_over(state, player_id)
        refutation = state.refutation
        if refutation is not None and refutation.refuter_id == player_id:
            a.must_show_card = ShowCardRequest(refutation.options, refutation.deadline)
        self._ability_options(state, player_id, a)

        turn = state.turn
        if turn is None or turn.active_player_id != player_id:
            a.reasons["turn"] = "Não é a sua vez."
            return
        if turn.state is TurnState.AGUARDANDO_REFUTACAO:
            a.reasons["turn"] = "Aguardando refutação."
            return

        choosing = turn.state is TurnState.ESCOLHENDO_MOVIMENTO
        a.can_roll = choosing
        if choosing:
            a.can_use_passage = self._movement.passage_target(state, player_id)
            a.can_stay = self._movement.can_stay(state, player_id)
            if a.can_use_passage is None:
                a.reasons["passage"] = "Não há passagem secreta aqui."
            if not a.can_stay:
                a.reasons["stay"] = "Só é possível permanecer se foi transportado."
        else:
            a.reasons["roll"] = "Você já se moveu neste turno."
        if turn.state is TurnState.MOVENDO:
            a.reachable = self._movement.reachable(state, player_id)

        blocked = self._suggestion.block_reason(state, player_id)
        a.can_suggest = blocked is None
        if blocked is not None:
            a.reasons["suggest"] = blocked[1]
        a.suggestion_room = room_of(state.pawn_pos(state.suspect_of(player_id)))

        a.can_accuse = turn.state in OPEN_ACCUSATION_STATES and not status.has_accused
        a.can_cancel_accusation = turn.state is TurnState.ACUSANDO
        a.can_confirm_accusation = turn.state is TurnState.ACUSANDO
        a.can_end_turn = turn.state in END_TURN_STATES

    def _ability_options(self, state: MatchState, player_id: str, a: Affordances) -> None:
        pending = armed.offer(state, player_id)
        a.ability_offer = pending.options if pending is not None else None
        held = armed.hand(state, player_id)
        intuition = armed.intuition(state, player_id)
        if held is None or intuition is None:
            return
        for ability_id, ready_at, uses_left in held.slots:
            denied = self._abilities.usable(state, player_id, ability_id)
            a.abilities.append(
                AbilityOption(
                    ability_id=ability_id,
                    usable=denied is None,
                    reason=denied[1] if denied is not None else None,
                    cost=ABILITIES_BY_ID[ability_id].cost,
                    ready_in=max(0, ready_at - intuition.turns),
                    uses_left=None if uses_left < 0 else uses_left,
                )
            )
