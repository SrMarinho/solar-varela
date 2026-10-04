"""How a bot plays the "Habilidades" mode: which ability to keep, and when to use one.

Like the rest of the brain it reads only the seat's own view (``affordances.abilities``
says what is usable right now) and answers with whitelisted client commands.
"""

from __future__ import annotations

import random
from collections.abc import Callable, Sequence
from typing import Any

from solar_varela.application import client_commands as cc
from solar_varela.application.bots.knowledge import GROUPS, Notebook
from solar_varela.application.projection.view import PlayerView
from solar_varela.domain.abilities.catalog import ABILITIES_BY_ID, TargetKind
from solar_varela.domain.catalog import ROOM_IDS

Use = cc.UseAbilityIn | None


def _target(**fields: Any) -> cc.AbilityTargetIn:
    """Built from the bot's own view, so already trusted: skip re-validating its ids."""
    return cc.AbilityTargetIn.model_construct(**fields)


def choose(offer: Sequence[str], rng: random.Random) -> cc.ChooseAbilityIn:
    best = max(offer, key=lambda a: (ABILITIES_BY_ID[a].bot_priority, rng.random()))
    return cc.ChooseAbilityIn(type="ChooseAbility", ability_id=best)


class AbilityPlanner:
    def __init__(self, rng: random.Random, targeted: bool) -> None:
        self._rng = rng
        # Easy bots only play abilities that need no target.
        self._targeted = targeted

    def plan(self, view: PlayerView, book: Notebook, targets: Sequence[str]) -> Use:
        for option in view.affordances.abilities:
            if not option.usable:
                continue
            ability = ABILITIES_BY_ID[option.ability_id]
            if ability.target is not TargetKind.NONE and not self._targeted:
                continue
            tactic = self._tactics().get(ability.id)
            if tactic is None:
                continue
            target = tactic(view, book, targets)
            if target is not None:
                return cc.UseAbilityIn(type="UseAbility", ability_id=ability.id, target=target)
        return None

    def _tactics(
        self,
    ) -> dict[str, Callable[[PlayerView, Notebook, Sequence[str]], cc.AbilityTargetIn | None]]:
        return {
            "lupa": self._unknown_hand,
            "dossie": self._sometimes(self._unknown_hand, 0.3),
            "interrogatorio": self._ask_about_candidate,
            "teoria": self._test_theory,
            "atalho": self._short_of_a_room,
            "segundo_folego": self._short_of_a_room,
            "passos_leves": self._sometimes(self._before_moving, 0.2),
            "pressao": self._sometimes(self._before_suggesting, 0.5),
            "imunidade": self._sometimes(self._before_moving, 0.3),
            "furto": self._richest_rival,
            "meditacao": self._low_on_intuition,
        }

    def _sometimes(
        self,
        tactic: Callable[[PlayerView, Notebook, Sequence[str]], cc.AbilityTargetIn | None],
        chance: float,
    ) -> Callable[[PlayerView, Notebook, Sequence[str]], cc.AbilityTargetIn | None]:
        def wrapped(
            view: PlayerView, book: Notebook, targets: Sequence[str]
        ) -> cc.AbilityTargetIn | None:
            return tactic(view, book, targets) if self._rng.random() < chance else None

        return wrapped

    # -- tactics --------------------------------------------------------------------
    @staticmethod
    def _rivals(view: PlayerView) -> list[str]:
        return [p.player_id for p in view.players if p.player_id != view.me.player_id]

    def _unknown_hand(
        self, view: PlayerView, book: Notebook, _: Sequence[str]
    ) -> cc.AbilityTargetIn | None:
        """Look into the rival whose hand the notebook knows least about."""

        def unknown(player: str) -> int:
            return sum(1 for group in GROUPS for c in group if book.get(c, player) is None)

        sizes = {p.player_id: p.hand_size for p in view.players}
        rivals = [p for p in self._rivals(view) if sizes.get(p, 0) > 0]
        if not rivals or book.solution() is not None:
            return None
        return _target(player_id=max(rivals, key=lambda p: (unknown(p), self._rng.random())))

    def _ask_about_candidate(
        self, view: PlayerView, book: Notebook, _: Sequence[str]
    ) -> cc.AbilityTargetIn | None:
        for group in GROUPS:
            candidates = [c for c in book.envelope_candidates(group) if book.holder(c) is None]
            if len(candidates) < 2:
                continue
            card = self._rng.choice(candidates)
            askable = [p for p in self._rivals(view) if book.get(card, p) is None]
            if askable:
                return _target(player_id=self._rng.choice(askable), card_id=card)
        return None

    def _test_theory(
        self, view: PlayerView, book: Notebook, _: Sequence[str]
    ) -> cc.AbilityTargetIn | None:
        picks = [book.envelope_candidates(group) for group in GROUPS]
        if any(len(p) == 1 for p in picks) and sum(len(p) for p in picks) <= 6:
            suspect, weapon, room = (self._rng.choice(p) for p in picks)
            return _target(suspect_id=suspect, weapon_id=weapon, room_id=room)
        return None

    @staticmethod
    def _short_of_a_room(
        view: PlayerView, book: Notebook, targets: Sequence[str]
    ) -> cc.AbilityTargetIn | None:
        reachable = view.affordances.reachable
        if not reachable:
            return None
        rooms = {r.to.room for r in reachable if r.to.kind == "room"}
        wanted = set(targets) or set(ROOM_IDS)
        return None if rooms & wanted else _target()

    @staticmethod
    def _before_moving(
        view: PlayerView, book: Notebook, _: Sequence[str]
    ) -> cc.AbilityTargetIn | None:
        return _target() if view.affordances.can_roll else None

    def _before_suggesting(
        self, view: PlayerView, book: Notebook, _: Sequence[str]
    ) -> cc.AbilityTargetIn | None:
        rivals = self._rivals(view)
        if not view.affordances.can_suggest or not rivals:
            return None
        return _target(player_id=self._rng.choice(rivals))

    def _richest_rival(
        self, view: PlayerView, book: Notebook, _: Sequence[str]
    ) -> cc.AbilityTargetIn | None:
        rich = [
            p for p in view.players if p.player_id != view.me.player_id and (p.intuition or 0) >= 2
        ]
        if not rich:
            return None
        return _target(player_id=max(rich, key=lambda p: p.intuition or 0).player_id)

    @staticmethod
    def _low_on_intuition(
        view: PlayerView, book: Notebook, _: Sequence[str]
    ) -> cc.AbilityTargetIn | None:
        mine = next((p for p in view.players if p.player_id == view.me.player_id), None)
        low = mine is not None and (mine.intuition or 0) <= 1
        return _target() if low and view.affordances.can_roll else None
