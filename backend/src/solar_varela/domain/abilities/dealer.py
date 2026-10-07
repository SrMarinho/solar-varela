"""Offers and draws of abilities. Every draw comes from ``d.rng`` and is stored in an
event, so a replay deals exactly the same abilities."""

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING

from solar_varela.domain import events as ev
from solar_varela.domain.abilities import armed
from solar_varela.domain.abilities.appliers import enabled
from solar_varela.domain.abilities.catalog import ABILITIES_BY_ID, MAX_ABILITIES, OFFER_SIZE
from solar_varela.domain.abilities.effects import playable_ids
from solar_varela.domain.state import MatchState

if TYPE_CHECKING:
    from solar_varela.domain.systems.base import Decision


def pool(state: MatchState, player_id: str | None = None, without: Iterable[str] = ()) -> list[str]:
    """Abilities nobody holds or is being offered. For ``player_id``, Intuition economy
    is left out unless they keep another ability to spend it on (``without``: abilities
    about to be spent or given up); if that leaves nothing, the whole pool."""
    taken = armed.taken(state)
    free = [a for a in playable_ids() if a not in taken]
    if player_id is None or has_spender(state, player_id, frozenset(without)):
        return free
    useful = [a for a in free if not ABILITIES_BY_ID[a].needs_spender]
    return useful or free


def has_spender(state: MatchState, player_id: str, without: frozenset[str] = frozenset()) -> bool:
    """Holds an ability, still usable, that costs Intuition for something other than
    more Intuition."""
    held = armed.hand(state, player_id)
    return held is not None and any(
        a not in without and uses != 0 and not ABILITIES_BY_ID[a].needs_spender
        for a, _, uses in held.slots
    )


def offer_all(d: Decision, order: Iterable[str]) -> None:
    """Start of the match: three abilities to choose from, for each player.

    Offers never overlap while the pool allows it; with too few playable abilities for
    the table, later seats draw from the whole set instead. Nobody holds anything yet, so
    Intuition economy is never offered here.
    """
    if not enabled(d.state):
        return
    openers = [a for a in playable_ids() if not ABILITIES_BY_ID[a].needs_spender]
    for player_id in order:
        candidates = pool(d.state, player_id)
        if len(candidates) < OFFER_SIZE:
            candidates = openers
        options = tuple(d.rng.sample(candidates, min(OFFER_SIZE, len(candidates))))
        d.emit(ev.AbilitiesOffered(player_id=player_id, options=options))


def auto_choose(d: Decision, player_id: str) -> None:
    """A player who ends a turn without choosing gets one of the three at random."""
    pending = armed.offer(d.state, player_id)
    if pending is None or not pending.options:
        return
    choice = d.rng.choice(sorted(pending.options))
    d.emit(ev.AbilityChosen(player_id=player_id, ability_id=choice, automatic=True))


def can_receive(state: MatchState, player_id: str) -> bool:
    held = armed.hand(state, player_id)
    return held is not None and len(held.slots) < MAX_ABILITIES


def draw(d: Decision, player_ids: Iterable[str], reason: str) -> list[str]:
    """One more ability from the pool for each listed player who has room for it."""
    given: list[str] = []
    for player_id in player_ids:
        if not can_receive(d.state, player_id):
            continue
        candidates = pool(d.state, player_id)
        if not candidates:
            break
        ability = d.rng.choice(candidates)
        d.emit(ev.AbilityDrawn(player_id=player_id, ability_id=ability, reason=reason))
        given.append(player_id)
    if given:
        d.emit(ev.AbilitiesDealt(player_ids=tuple(given), reason=reason))
    return given


def after_failed_accusation(d: Decision) -> None:
    """A wrong accusation stirs the case: every player still in it draws one ability."""
    if not enabled(d.state):
        return
    state = d.state
    draw(d, [p for p in state.turn_order if state.is_active_participant(p)], "acusacao")
