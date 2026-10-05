"""Whether an ability may be used now, and on what. Shared by ``AbilitySystem`` (which
enforces it) and the affordances (which show it), like the other rule objects."""

from __future__ import annotations

from solar_varela.domain.abilities import armed
from solar_varela.domain.abilities.appliers import enabled
from solar_varela.domain.abilities.catalog import ABILITIES_BY_ID, TargetKind
from solar_varela.domain.abilities.effects import EFFECTS
from solar_varela.domain.catalog import (
    ALL_CARD_IDS,
    DICE_FACES,
    ROOMS_BY_ID,
    SUSPECTS_BY_ID,
    WEAPONS_BY_ID,
)
from solar_varela.domain.commands import AbilityTarget
from solar_varela.domain.errors import ErrorCode
from solar_varela.domain.state import MatchPhase, MatchState, TurnState

Denial = tuple[ErrorCode, str]

# Moments of the own turn when abilities can be played.
USABLE_STATES = (
    TurnState.ESCOLHENDO_MOVIMENTO,
    TurnState.MOVENDO,
    TurnState.NO_COMODO,
    TurnState.NO_CORREDOR,
    TurnState.POS_PALPITE,
)


class AbilityRules:
    def usable(self, state: MatchState, player_id: str, ability_id: str) -> Denial | None:
        """Why ``ability_id`` cannot be used right now (``None`` if it can)."""
        if not enabled(state) or state.phase is not MatchPhase.EM_ANDAMENTO:
            return ErrorCode.MODE_DISABLED, "Habilidades não estão ativas nesta partida."
        if ability_id not in EFFECTS:
            return ErrorCode.UNKNOWN_ABILITY, "Habilidade desconhecida."
        held = armed.slot(state, player_id, ability_id)
        if held is None:
            return ErrorCode.ABILITY_NOT_HELD, "Você não tem essa habilidade."
        turn = state.turn
        if turn is None or turn.active_player_id != player_id:
            return ErrorCode.NOT_YOUR_TURN, "Habilidades só podem ser usadas na sua vez."
        if turn.state not in USABLE_STATES:
            return ErrorCode.INVALID_PHASE, "Indisponível neste momento do turno."
        _, ready_at, uses_left = held
        if uses_left == 0:
            return ErrorCode.ABILITY_SPENT, "Já usada nesta partida."
        intuition = armed.intuition(state, player_id)
        assert intuition is not None
        if intuition.turns < ready_at:
            wait = ready_at - intuition.turns
            return (
                ErrorCode.ABILITY_COOLDOWN,
                f"Recarregando: disponível em {wait} turno{'s' if wait > 1 else ''}.",
            )
        if armed.active(state, player_id, armed.BLOCKED) is not None:
            return ErrorCode.ABILITY_UNAVAILABLE, "Bloqueio: sem habilidades neste turno."
        cost = ABILITIES_BY_ID[ability_id].cost
        if intuition.points < cost:
            return ErrorCode.NOT_ENOUGH_INTUITION, f"Precisa de {cost} de Intuição."
        reason = EFFECTS[ability_id].ready(state, player_id)
        if reason is not None:
            return ErrorCode.ABILITY_UNAVAILABLE, reason
        return None

    def target_error(
        self, state: MatchState, player_id: str, ability_id: str, target: AbilityTarget
    ) -> str | None:
        kind = ABILITIES_BY_ID[ability_id].target
        reason = _shape_error(state, player_id, kind, target)
        if reason is not None:
            return reason
        return EFFECTS[ability_id].check_target(state, player_id, target)


def _shape_error(
    state: MatchState, player_id: str, kind: TargetKind, t: AbilityTarget
) -> str | None:
    if kind in (TargetKind.PLAYER, TargetKind.PLAYER_CARD):
        if t.player_id is None or t.player_id not in state.turn_order:
            return "Escolha um jogador."
        if t.player_id == player_id:
            return "Escolha outro jogador."
    if kind in (TargetKind.PLAYER_CARD, TargetKind.CARD) and t.card_id not in ALL_CARD_IDS:
        return "Escolha uma carta."
    if kind is TargetKind.SUSPECT and t.suspect_id not in SUSPECTS_BY_ID:
        return "Escolha um suspeito."
    if kind is TargetKind.WEAPON and t.weapon_id not in WEAPONS_BY_ID:
        return "Escolha uma arma."
    if kind is TargetKind.ROOM and t.room_id not in ROOMS_BY_ID:
        return "Escolha um cômodo."
    if kind is TargetKind.VALUE and (t.value is None or not 1 <= t.value <= DICE_FACES):
        return f"Escolha um valor de 1 a {DICE_FACES}."
    if kind is TargetKind.TRIO and (
        t.suspect_id not in SUSPECTS_BY_ID
        or t.weapon_id not in WEAPONS_BY_ID
        or t.room_id not in ROOMS_BY_ID
    ):
        return "Escolha suspeito, arma e cômodo."
    if kind is TargetKind.ABILITY and (
        t.ability_id is None or armed.slot(state, player_id, t.ability_id) is None
    ):
        return "Escolha uma das suas habilidades."
    return None
