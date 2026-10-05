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
from solar_varela.domain.catalog import ROOM_IDS, ROOMS_BY_ID

PASSAGE_ROOMS = frozenset(r for r in ROOM_IDS if ROOMS_BY_ID[r].secret_passage_to)

Use = cc.UseAbilityIn | None
Tactic = Callable[[PlayerView, Notebook, Sequence[str]], cc.AbilityTargetIn | None]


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
            "boato": self._rumor,
            "olhar_atento": self._sometimes(self._unsolved, 0.3),
            "grampo": self._sometimes(self._unknown_hand, 0.3),
            "diario": self._unsolved,
            "testemunho": self._unsolved,
            "contraprova": self._ready_to_suggest,
            "leitura_labial": self._ready_to_suggest,
            "retrato": self._locate(0, "suspect_id"),
            "laudo": self._locate(1, "weapon_id"),
            "planta": self._locate(2, "room_id"),
            "teoria": self._test_theory,
            "atalho": self._short_of_a_room,
            "segundo_folego": self._short_of_a_room,
            "dado_viciado": self._load_the_dice,
            "corrida": self._sometimes(self._before_moving, 0.4),
            "insistencia": self._unsolved,
            "distancia": self._remote_suggestion,
            "segundo_palpite": self._unsolved,
            "testemunha_chave": self._sometimes(self._before_suggesting, 0.4),
            "escolha_forcada": self._force_a_card,
            "grupo": self._ready_to_suggest,
            "alibi": self._sometimes(self._before_moving, 0.3),
            "fumaca": self._sometimes(self._ready_to_suggest, 0.3),
            "disfarce": self._sometimes(self._before_moving, 0.2),
            "contraespionagem": self._sometimes(self._before_moving, 0.3),
            "atraso": self._sometimes(self._any_rival, 0.4),
            "bloqueio": self._sometimes(self._any_rival, 0.4),
            "inspiracao": self._always,
            "cafe": self._sometimes(self._before_moving, 0.5),
            "concentracao": self._always,
            "heranca": self._always,
            "troca": self._swap_the_weakest,
            "passos_leves": self._sometimes(self._before_moving, 0.2),
            "pressao": self._sometimes(self._before_suggesting, 0.5),
            "imunidade": self._sometimes(self._before_moving, 0.3),
            "furto": self._richest_rival,
            "meditacao": self._low_on_intuition,
            "chave_mestra": self._master_key,
            "atalho_secreto": self._secret_shortcut,
            "carona": self._ride_along,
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

    def _open_candidates(self, book: Notebook, group: Sequence[str]) -> list[str]:
        """Envelope candidates whose holder is still unknown, if the group is undecided."""
        candidates = [c for c in book.envelope_candidates(group) if book.holder(c) is None]
        return candidates if len(candidates) >= 2 else []

    def _rumor(
        self, view: PlayerView, book: Notebook, _: Sequence[str]
    ) -> cc.AbilityTargetIn | None:
        for group in GROUPS:
            candidates = self._open_candidates(book, group)
            if candidates:
                return _target(card_id=self._rng.choice(candidates))
        return None

    def _locate(self, index: int, field: str) -> Tactic:
        def tactic(view: PlayerView, book: Notebook, _: Sequence[str]) -> cc.AbilityTargetIn | None:
            candidates = self._open_candidates(book, GROUPS[index])
            return _target(**{field: self._rng.choice(candidates)}) if candidates else None

        return tactic

    @staticmethod
    def _unsolved(view: PlayerView, book: Notebook, _: Sequence[str]) -> cc.AbilityTargetIn | None:
        return _target() if book.solution() is None else None

    @staticmethod
    def _ready_to_suggest(
        view: PlayerView, book: Notebook, _: Sequence[str]
    ) -> cc.AbilityTargetIn | None:
        unsolved = book.solution() is None
        return _target() if unsolved and view.affordances.can_suggest else None

    def _load_the_dice(
        self, view: PlayerView, book: Notebook, targets: Sequence[str]
    ) -> cc.AbilityTargetIn | None:
        short = self._short_of_a_room(view, book, targets)
        return None if short is None else _target(value=6)

    @staticmethod
    def _always(view: PlayerView, book: Notebook, _: Sequence[str]) -> cc.AbilityTargetIn | None:
        """The affordance already says it is worth it (e.g. something is recharging)."""
        return _target()

    def _any_rival(
        self, view: PlayerView, book: Notebook, _: Sequence[str]
    ) -> cc.AbilityTargetIn | None:
        rivals = self._rivals(view)
        return _target(player_id=self._rng.choice(rivals)) if rivals else None

    def _remote_suggestion(
        self, view: PlayerView, book: Notebook, _: Sequence[str]
    ) -> cc.AbilityTargetIn | None:
        """Moved but ended outside a room it can suggest in: suggest from here."""
        moved = not view.affordances.can_roll and not view.affordances.reachable
        if not moved or view.affordances.can_suggest or book.solution() is not None:
            return None
        suspect, weapon, room = (self._rng.choice(book.envelope_candidates(g)) for g in GROUPS)
        return _target(suspect_id=suspect, weapon_id=weapon, room_id=room)

    def _force_a_card(
        self, view: PlayerView, book: Notebook, _: Sequence[str]
    ) -> cc.AbilityTargetIn | None:
        if not view.affordances.can_suggest:
            return None
        return self._rumor(view, book, _)

    @staticmethod
    def _swap_the_weakest(
        view: PlayerView, book: Notebook, _: Sequence[str]
    ) -> cc.AbilityTargetIn | None:
        held = [o.ability_id for o in view.affordances.abilities if o.ability_id != "troca"]
        if not held:
            # Troca alone in the hand: trade it for something playable.
            return _target(ability_id="troca")
        weak = [a for a in held if ABILITIES_BY_ID[a].bot_priority <= 2]
        if not weak:
            return None
        return _target(ability_id=min(weak, key=lambda a: ABILITIES_BY_ID[a].bot_priority))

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
    def _my_room(view: PlayerView) -> str | None:
        suspect = view.me.suspect_id
        board = view.board
        pos = board.pawns.get(suspect) if board is not None and suspect else None
        return pos.room if pos is not None and pos.kind == "room" else None

    def _wanted_rooms(self, view: PlayerView, book: Notebook, targets: Sequence[str]) -> list[str]:
        """Rooms worth a trip, before rolling, when the case is still open."""
        if not view.affordances.can_roll or book.solution() is not None:
            return []
        here = self._my_room(view)
        return [r for r in targets if r != here]

    def _master_key(
        self, view: PlayerView, book: Notebook, targets: Sequence[str]
    ) -> cc.AbilityTargetIn | None:
        """No suggestion this turn, but the next one starts inside a room that matters."""
        wanted = self._wanted_rooms(view, book, targets)
        if not wanted or self._my_room(view) in targets or self._rng.random() > 0.5:
            return None
        return _target(room_id=wanted[0])

    def _secret_shortcut(
        self, view: PlayerView, book: Notebook, targets: Sequence[str]
    ) -> cc.AbilityTargetIn | None:
        passages = [r for r in self._wanted_rooms(view, book, targets) if r in PASSAGE_ROOMS]
        return _target(room_id=passages[0]) if passages else None

    def _ride_along(
        self, view: PlayerView, book: Notebook, targets: Sequence[str]
    ) -> cc.AbilityTargetIn | None:
        wanted = set(self._wanted_rooms(view, book, targets))
        board = view.board
        if not wanted or board is None:
            return None
        for player in view.players:
            pos = board.pawns.get(player.suspect_id or "")
            if player.player_id != view.me.player_id and pos and pos.room in wanted:
                return _target(player_id=player.player_id)
        return None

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
