"""Abilities that change a suggestion and its refutation. ``SuggestionSystem`` calls these
hooks at fixed points; in the classic mode nobody has armed effects, so each is a no-op."""

from __future__ import annotations

from typing import TYPE_CHECKING

from solar_varela.domain import events as ev
from solar_varela.domain.abilities import armed

if TYPE_CHECKING:
    from solar_varela.domain.systems.base import Decision


def _trigger(d: Decision, player_id: str, kind: str, effect: armed.Effect) -> None:
    d.emit(ev.EffectTriggered(player_id=player_id, kind=kind, ability_id=effect[1]))


# -- before anyone is asked -----------------------------------------------------------
def hidden(d: Decision, suggester: str) -> bool:
    """Cortina de fumaça: the table only learns that a suggestion was made."""
    effect = armed.active(d.state, suggester, armed.SMOKE)
    if effect is None:
        return False
    _trigger(d, suggester, armed.SMOKE, effect)
    d.emit(ev.SuggestionHidden(player_id=suggester))
    return True


def refuters(d: Decision, suggester: str) -> list[str]:
    """Who is asked, in order: the next seats; only one (Testemunha-chave); or starting
    from a chosen one (Pressão)."""
    state = d.state
    order = state.turn_order
    start = order.index(suggester)
    others = [order[(start + offset) % len(order)] for offset in range(1, len(order))]
    witness = armed.active(state, suggester, armed.ONLY_REFUTER)
    if witness is not None:
        _trigger(d, suggester, armed.ONLY_REFUTER, witness)
        if witness[2] in others:
            return [witness[2]]
    pressure = armed.active(state, suggester, armed.REFUTE_FIRST)
    if pressure is None:
        return others
    _trigger(d, suggester, armed.REFUTE_FIRST, pressure)
    if pressure[2] not in others:
        return others
    first = others.index(pressure[2])
    return others[first:] + others[:first]


def read_lips(d: Decision, suggester: str, asked: list[str], cited: set[str]) -> None:
    """Leitura labial: the suggester learns everyone who could refute."""
    effect = armed.active(d.state, suggester, armed.LIP_READ)
    if effect is None:
        return
    able = tuple(p for p in asked if cited.intersection(d.state.hand(p)))
    _trigger(d, suggester, armed.LIP_READ, effect)
    d.emit(ev.RefutersKnown(player_id=suggester, refuter_ids=able))


def forced_card(d: Decision, suggester: str) -> str | None:
    """Escolha forçada: the card the refuter must show if they hold it."""
    effect = armed.active(d.state, suggester, armed.FORCED_CARD)
    if effect is None:
        return None
    _trigger(d, suggester, armed.FORCED_CARD, effect)
    return effect[2]


def group(d: Decision, suggester: str) -> bool:
    """Interrogatório em grupo: everyone able to refute shows a card."""
    effect = armed.active(d.state, suggester, armed.GROUP)
    if effect is None:
        return False
    _trigger(d, suggester, armed.GROUP, effect)
    return True


# -- while asking -----------------------------------------------------------------------
def alibi(d: Decision, candidate: str) -> bool:
    """Álibi: a player who could refute passes once, without the table learning why."""
    effect = armed.active(d.state, candidate, armed.ALIBI)
    if effect is None:
        return False
    _trigger(d, candidate, armed.ALIBI, effect)
    d.emit(ev.RefutationSkipped(player_id=candidate))
    return True


def show_the_rest(d: Decision, suggester: str, rest: list[str], cited: set[str]) -> None:
    """Interrogatório em grupo: the others who could refute each show a random card."""
    for candidate in rest:
        matches = sorted(cited.intersection(d.state.hand(candidate)))
        if matches:
            d.emit(
                ev.CardDisclosed(
                    player_id=suggester,
                    card_id=d.rng.choice(matches),
                    from_player_id=candidate,
                    ability_id="grupo",
                )
            )


# -- after a card is shown --------------------------------------------------------------
def spy(d: Decision, suggester: str, refuter: str, card_id: str) -> None:
    """Olhar atento (next card shown to anyone) and Grampo (cards shown by one player)."""
    for watcher, effect in armed.everyone(d.state, armed.WATCH):
        if watcher in (suggester, refuter):
            continue
        _trigger(d, watcher, armed.WATCH, effect)
        d.emit(
            ev.CardDisclosed(
                player_id=watcher, card_id=card_id, from_player_id=refuter, ability_id=effect[1]
            )
        )
    for listener, effect in armed.everyone(d.state, armed.TAP):
        if effect[2] != refuter or listener in (suggester, refuter):
            continue
        d.emit(
            ev.CardDisclosed(
                player_id=listener, card_id=card_id, from_player_id=refuter, ability_id=effect[1]
            )
        )


def counter_proof(d: Decision, suggester: str, refuter: str, cited: set[str]) -> None:
    """Contraprova: the next player after the refuter who could also refute shows one."""
    effect = armed.active(d.state, suggester, armed.COUNTER_PROOF)
    if effect is None:
        return
    _trigger(d, suggester, armed.COUNTER_PROOF, effect)
    order = d.state.turn_order
    start = order.index(refuter)
    for offset in range(1, len(order)):
        candidate = order[(start + offset) % len(order)]
        if candidate == suggester:
            return
        matches = sorted(cited.intersection(d.state.hand(candidate)))
        if matches:
            d.emit(
                ev.CardDisclosed(
                    player_id=suggester,
                    card_id=d.rng.choice(matches),
                    from_player_id=candidate,
                    ability_id=effect[1],
                )
            )
            return
