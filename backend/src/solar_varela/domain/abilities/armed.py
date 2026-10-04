"""Read-only queries over the abilities components, for the rules and the hooks the
classic systems call (all answer "nothing" in the classic mode)."""

from __future__ import annotations

from solar_varela.domain.components import AbilityHand, AbilityOffer, ArmedEffects, Intuition
from solar_varela.domain.state import MatchState

Effect = tuple[str, str, str, int]

# Armed effect kinds.
WALK_THROUGH = "walk_through"
REFUTE_FIRST = "refute_first"
IMMUNE = "immune"
SECOND_CHANCE = "second_chance"


def intuition(state: MatchState, player_id: str) -> Intuition | None:
    return state.world.try_get(state.player_entity(player_id), Intuition)


def hand(state: MatchState, player_id: str) -> AbilityHand | None:
    return state.world.try_get(state.player_entity(player_id), AbilityHand)


def offer(state: MatchState, player_id: str) -> AbilityOffer | None:
    return state.world.try_get(state.player_entity(player_id), AbilityOffer)


def slot(state: MatchState, player_id: str, ability_id: str) -> tuple[str, int, int] | None:
    held = hand(state, player_id)
    if held is None:
        return None
    return next((s for s in held.slots if s[0] == ability_id), None)


def active(state: MatchState, player_id: str, kind: str) -> Effect | None:
    armed = state.world.try_get(state.player_entity(player_id), ArmedEffects)
    if armed is None:
        return None
    return next((e for e in armed.effects if e[0] == kind), None)


def taken(state: MatchState) -> set[str]:
    """Abilities someone holds or is being offered: out of the draw pool."""
    ids: set[str] = set()
    for _, held in state.world.query(AbilityHand):
        ids.update(s[0] for s in held.slots)
    for _, pending in state.world.query(AbilityOffer):
        ids.update(pending.options)
    return ids
