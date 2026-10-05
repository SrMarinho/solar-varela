"""State changes of the "Habilidades" mode. Registered by ``StateEvolver`` like any other
applier; kept here so the classic rules read the same as before."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from solar_varela.domain import events as ev
from solar_varela.domain.abilities.armed import COFFEE
from solar_varela.domain.abilities.catalog import (
    ABILITIES_BY_ID,
    COFFEE_BONUS,
    INTUITION_CAP,
    INTUITION_PER_TURN,
    INTUITION_START,
    MODE_ABILITIES,
)
from solar_varela.domain.components import (
    AbilityHand,
    AbilityOffer,
    ArmedEffects,
    Intuition,
    PlayerInfo,
    PlayerStatus,
    SeenCards,
    TurnFlags,
)
from solar_varela.domain.state import MatchState, TurnState

Register = Callable[[type[Any], Callable[[MatchState, Any], None]], None]


def register(on: Register) -> None:
    on(ev.AbilitiesOffered, _offered)
    on(ev.AbilityChosen, _chosen)
    on(ev.AbilityDrawn, _drawn)
    on(ev.AbilitiesDealt, _noop)
    on(ev.AbilityUsed, _used)
    on(ev.IntuitionChanged, _intuition_changed)
    on(ev.EffectArmed, _armed)
    on(ev.EffectTriggered, _triggered)
    on(ev.CardDisclosed, _card_disclosed)
    on(ev.QueryAnswered, _noop)
    on(ev.CardLocated, _noop)
    on(ev.RefutersKnown, _noop)
    on(ev.SuggestionBarred, _suggestion_barred)
    on(ev.SuggestionHidden, _noop)
    on(ev.RefutationSkipped, _noop)
    on(ev.SuggestionLockLifted, _lock_lifted)
    on(ev.SuggestionGranted, _suggestion_granted)
    on(ev.AbilityBlocked, _noop)
    on(ev.CooldownReduced, _cooldown_reduced)
    on(ev.IntuitionCapRaised, _cap_raised)
    on(ev.HandProfiled, _noop)
    on(ev.TheoryScored, _noop)
    on(ev.MovementBonus, _movement_bonus)
    on(ev.MovementForfeited, _movement_forfeited)
    on(ev.AccusationForgiven, _accusation_forgiven)


def _noop(state: MatchState, event: ev.Event) -> None:
    return None


def enabled(state: MatchState) -> bool:
    return state.settings.mode == MODE_ABILITIES


# -- hooks from the classic appliers -------------------------------------------------
def on_match_started(state: MatchState) -> None:
    if not enabled(state):
        return
    for entity, _ in state.world.query(PlayerInfo):
        state.world.add(entity, Intuition(points=INTUITION_START, cap=INTUITION_CAP))
        state.world.add(entity, AbilityHand())
        state.world.add(entity, ArmedEffects())


def on_turn_started(state: MatchState, player_id: str) -> None:
    """Each own turn: +1 Intuição, and effects that lasted "until your next turn" end."""
    entity = state.player_entity(player_id)
    intuition = state.world.try_get(entity, Intuition)
    if intuition is None:
        return
    intuition.turns += 1
    armed = state.world.get(entity, ArmedEffects)
    # Café forte: armed last turn, pays out now, before it expires below.
    coffee = COFFEE_BONUS if any(e[0] == COFFEE for e in armed.effects) else 0
    intuition.points = min(intuition.cap, intuition.points + INTUITION_PER_TURN + coffee)
    armed.effects = tuple(e for e in armed.effects if not (e[3] and e[3] <= intuition.turns))


# -- appliers ---------------------------------------------------------------------
def _offered(state: MatchState, e: ev.AbilitiesOffered) -> None:
    state.world.add(state.player_entity(e.player_id), AbilityOffer(options=e.options))


def _gain(state: MatchState, player_id: str, ability_id: str) -> None:
    hand = state.world.get(state.player_entity(player_id), AbilityHand)
    uses = ABILITIES_BY_ID[ability_id].uses
    hand.slots = (*hand.slots, (ability_id, 0, -1 if uses is None else uses))


def _chosen(state: MatchState, e: ev.AbilityChosen) -> None:
    state.world.remove(state.player_entity(e.player_id), AbilityOffer)
    _gain(state, e.player_id, e.ability_id)


def _drawn(state: MatchState, e: ev.AbilityDrawn) -> None:
    if e.replaces:
        hand = state.world.get(state.player_entity(e.player_id), AbilityHand)
        hand.slots = tuple(s for s in hand.slots if s[0] != e.replaces)
    _gain(state, e.player_id, e.ability_id)


def _used(state: MatchState, e: ev.AbilityUsed) -> None:
    entity = state.player_entity(e.player_id)
    intuition = state.world.get(entity, Intuition)
    intuition.points -= e.cost
    hand = state.world.get(entity, AbilityHand)
    hand.slots = tuple(
        (aid, intuition.turns + e.cooldown, uses - 1 if uses > 0 else uses)
        if aid == e.ability_id
        else (aid, ready, uses)
        for aid, ready, uses in hand.slots
    )


def _intuition_changed(state: MatchState, e: ev.IntuitionChanged) -> None:
    intuition = state.world.get(state.player_entity(e.player_id), Intuition)
    intuition.points = max(0, min(intuition.cap, intuition.points + e.delta))


def _armed(state: MatchState, e: ev.EffectArmed) -> None:
    armed = state.world.get(state.player_entity(e.player_id), ArmedEffects)
    armed.effects = (*armed.effects, (e.kind, e.ability_id, e.target, e.expires_at))


def _triggered(state: MatchState, e: ev.EffectTriggered) -> None:
    if not e.consumed:
        return
    armed = state.world.get(state.player_entity(e.player_id), ArmedEffects)
    kept: list[tuple[str, str, str, int]] = []
    spent = False
    for effect in armed.effects:
        if not spent and effect[0] == e.kind:
            spent = True
            continue
        kept.append(effect)
    armed.effects = tuple(kept)


def _card_disclosed(state: MatchState, e: ev.CardDisclosed) -> None:
    seen = state.world.get(state.player_entity(e.player_id), SeenCards)
    turn = state.turn.number if state.turn is not None else 0
    seen.entries = (*seen.entries, (e.card_id, e.from_player_id, turn))


def _movement_bonus(state: MatchState, e: ev.MovementBonus) -> None:
    assert state.turn is not None
    state.turn.bonus += e.amount


def _movement_forfeited(state: MatchState, e: ev.MovementForfeited) -> None:
    turn = state.turn
    assert turn is not None
    in_room = state.pawn_pos(state.suspect_of(e.player_id)).startswith("@")
    turn.state = TurnState.NO_COMODO if in_room else TurnState.NO_CORREDOR
    # Staying put is not "having been moved here": no new right to suggest in this room.
    if in_room and turn.started_in_room:
        flags = state.world.get(state.player_entity(e.player_id), TurnFlags)
        if not flags.transported:
            flags.suggestion_lock_room = turn.started_in_room


def _lock_lifted(state: MatchState, e: ev.SuggestionLockLifted) -> None:
    state.world.get(state.player_entity(e.player_id), TurnFlags).suggestion_lock_room = None


def _suggestion_granted(state: MatchState, e: ev.SuggestionGranted) -> None:
    turn = state.turn
    assert turn is not None
    turn.has_suggested = False
    turn.state = TurnState.NO_COMODO
    # The first suggestion locked this room; the second one is made right here.
    state.world.get(state.player_entity(e.player_id), TurnFlags).suggestion_lock_room = None


def _cooldown_reduced(state: MatchState, e: ev.CooldownReduced) -> None:
    hand = state.world.get(state.player_entity(e.player_id), AbilityHand)
    hand.slots = tuple(
        (aid, ready if aid == e.except_id else max(0, ready - e.amount), uses)
        for aid, ready, uses in hand.slots
    )


def _cap_raised(state: MatchState, e: ev.IntuitionCapRaised) -> None:
    state.world.get(state.player_entity(e.player_id), Intuition).cap += e.amount


def _suggestion_barred(state: MatchState, e: ev.SuggestionBarred) -> None:
    assert state.turn is not None
    state.turn.suggestion_barred = True


def _accusation_forgiven(state: MatchState, e: ev.AccusationForgiven) -> None:
    state.world.get(state.player_entity(e.player_id), PlayerStatus).has_accused = False
