"""Engine invariants (GDD 3.11). Used by property tests after every apply."""

from __future__ import annotations

from collections import Counter

from solar_varela.domain.board import is_room
from solar_varela.domain.catalog import ALL_CARD_IDS, CardKind, card_kind
from solar_varela.domain.components import CardLocation, CardPlace, PlayerState
from solar_varela.domain.state import MatchPhase, MatchState, TurnState


def check_invariants(state: MatchState) -> list[str]:
    if state.phase is not MatchPhase.EM_ANDAMENTO and state.phase is not MatchPhase.FINALIZADA:
        return []
    errors: list[str] = []

    located = {e.removeprefix("card:") for e, _ in state.world.query(CardLocation)}
    if located != set(ALL_CARD_IDS):
        errors.append("every card must be in exactly one place")

    envelope = state.cards_at(CardPlace.ENVELOPE)
    kinds = Counter(card_kind(c) for c in envelope)
    if kinds != Counter({CardKind.SUSPECT: 1, CardKind.WEAPON: 1, CardKind.ROOM: 1}):
        errors.append("envelope must hold one suspect, one weapon and one room")

    tiles = [p for p in state.pawn_positions().values() if not is_room(p)]
    if len(tiles) != len(set(tiles)):
        errors.append("at most one pawn per corridor tile")

    if state.phase is MatchPhase.EM_ANDAMENTO:
        turn = state.turn
        if turn is None:
            errors.append("a running match needs an active player")
        else:
            if state.status(turn.active_player_id).state is PlayerState.ELIMINADO:
                errors.append("eliminated player cannot be active")
            pending = state.refutation is not None
            if pending != (turn.state is TurnState.AGUARDANDO_REFUTACAO):
                errors.append("refutation state mismatch")
    return errors
