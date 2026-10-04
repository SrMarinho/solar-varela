"""Bot strategies (Strategy pattern): pick the next command from the bot's own view.

A brain only ever sees a ``PlayerView`` and the events visible to its seat, and only
answers with whitelisted client commands, so it cannot do anything a person could not.
"""

from __future__ import annotations

import random
from collections import deque
from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache
from typing import Protocol

from solar_varela.application import client_commands as cc
from solar_varela.application.bots.abilities import AbilityPlanner, choose
from solar_varela.application.bots.knowledge import (
    GROUPS,
    Notebook,
    collect_one_ofs,
    derive_marks,
    resolve,
)
from solar_varela.application.projection.projector import position_key
from solar_varela.application.projection.view import EventView, PlayerView, ReachableTarget
from solar_varela.domain.board import BOARD, Pos, is_room, room_of, room_pos
from solar_varela.domain.catalog import ROOM_IDS, SUSPECT_IDS, WEAPON_IDS

BotCommand = (
    cc.ShowCardIn
    | cc.SetReadyIn
    | cc.ReturnFromAwayIn
    | cc.RollDiceIn
    | cc.MoveToIn
    | cc.UseSecretPassageIn
    | cc.StayInRoomIn
    | cc.MakeSuggestionIn
    | cc.OpenAccusationIn
    | cc.ConfirmAccusationIn
    | cc.CancelAccusationIn
    | cc.EndTurnIn
    | cc.ChooseAbilityIn
    | cc.UseAbilityIn
)

UNREACHABLE = 10_000


class BotBrain(Protocol):
    def decide(self, view: PlayerView, events: Sequence[EventView]) -> BotCommand | None:
        """The next command for this seat, or ``None`` when nothing is expected of it."""
        ...


@lru_cache(maxsize=1)
def room_distances() -> dict[str, dict[Pos, int]]:
    """Steps from every position to each room, ignoring pawns (rooms are not crossed)."""
    result: dict[str, dict[Pos, int]] = {}
    for room_id in ROOM_IDS:
        target = room_pos(room_id)
        distance = {target: 0}
        queue: deque[Pos] = deque([target])
        while queue:
            current = queue.popleft()
            if current != target and is_room(current):
                continue
            for neighbor in BOARD.neighbors(current):
                if neighbor not in distance:
                    distance[neighbor] = distance[current] + 1
                    queue.append(neighbor)
        result[room_id] = distance
    return result


@dataclass(frozen=True, slots=True)
class Style:
    """Knobs that separate difficulty levels."""

    chained_deduction: bool  # use "one of" clues and hand sizes
    wander: float  # chance of a random destination instead of the best one
    skip_suggestion: float  # chance of not suggesting when allowed


NORMAL = Style(chained_deduction=True, wander=0.0, skip_suggestion=0.0)
EASY = Style(chained_deduction=False, wander=0.3, skip_suggestion=0.15)


class DeductionBrain:
    """Walks to rooms that may hold the crime, suggests unknown cards, accuses when sure."""

    def __init__(self, style: Style, rng: random.Random | None = None) -> None:
        self._style = style
        self._rng = rng or random.Random()
        self._abilities = AbilityPlanner(self._rng, targeted=style.chained_deduction)

    # -- entry point -------------------------------------------------------------
    def decide(self, view: PlayerView, events: Sequence[EventView]) -> BotCommand | None:
        a = view.affordances
        me = view.me
        if a.must_show_card is not None:
            return cc.ShowCardIn(
                type="ShowCard", card_id=self._card_to_show(view, events, a.must_show_card.options)
            )
        if view.phase == "lobby":
            if a.can_set_ready and me.suspect_id is not None and not me.ready:
                return cc.SetReadyIn(type="SetReady", ready=True)
            return None
        if view.phase != "em_andamento" or view.turn is None:
            return None
        if me.status == "ausente" and a.can_return_from_away:
            return cc.ReturnFromAwayIn(type="ReturnFromAway")
        if view.turn.active_player_id != me.player_id:
            return None
        return self._my_turn(view, events)

    # -- my turn -----------------------------------------------------------------------
    def _my_turn(self, view: PlayerView, events: Sequence[EventView]) -> BotCommand | None:
        a = view.affordances
        book = self.notebook(view, events)
        solution = book.solution()

        if a.can_confirm_accusation:
            if solution is None:
                return cc.CancelAccusationIn(type="CancelAccusation")
            suspect, weapon, room = solution
            return cc.ConfirmAccusationIn(
                type="ConfirmAccusation", suspect_id=suspect, weapon_id=weapon, room_id=room
            )
        if solution is not None and a.can_accuse:
            return cc.OpenAccusationIn(type="OpenAccusation")
        if a.ability_offer:
            return choose(a.ability_offer, self._rng)
        ability = self._abilities.plan(view, book, self._target_rooms(book, exclude=None))
        if ability is not None:
            return ability
        if a.can_suggest and self._rng.random() >= self._style.skip_suggestion:
            suspect, weapon = self._suggestion(view, book)
            return cc.MakeSuggestionIn(type="MakeSuggestion", suspect_id=suspect, weapon_id=weapon)
        if a.reachable:
            return cc.MoveToIn(type="MoveTo", path=self._path(a.reachable, book, view))
        here = self._room_here(view)
        targets = self._target_rooms(book, exclude=None)
        if a.can_stay and here in targets:
            return cc.StayInRoomIn(type="StayInRoom")
        if a.can_use_passage and a.can_use_passage in targets and here not in targets:
            return cc.UseSecretPassageIn(type="UseSecretPassage")
        if a.can_roll:
            return cc.RollDiceIn(type="RollDice")
        if a.can_end_turn:
            return cc.EndTurnIn(type="EndTurn")
        return None

    def notebook(self, view: PlayerView, events: Sequence[EventView]) -> Notebook:
        book = derive_marks(view, events)
        if not self._style.chained_deduction:
            return resolve(book)
        sizes = {p.player_id: p.hand_size for p in view.players}
        return resolve(book, collect_one_ofs(events, view.me.player_id), sizes)

    # -- choices -------------------------------------------------------------------------
    def _target_rooms(self, book: Notebook, exclude: str | None) -> list[str]:
        """Rooms worth a suggestion: possible crime rooms, or any room once it is known."""
        candidates = book.envelope_candidates(ROOM_IDS)
        if len(candidates) == 1:
            # Room solved: any room still lets us ask about suspects and weapons.
            candidates = list(ROOM_IDS)
        return [r for r in candidates if r != exclude] or list(candidates)

    def _path(
        self, reachable: Sequence[ReachableTarget], book: Notebook, view: PlayerView
    ) -> list[str]:
        if self._rng.random() < self._style.wander:
            choice = self._rng.choice(list(reachable))
            return [position_key(p) for p in choice.path]
        targets = self._target_rooms(book, exclude=self._locked_room(view))
        distances = room_distances()

        def score(option: ReachableTarget) -> tuple[int, float]:
            key = position_key(option.to)
            room = room_of(key)
            if room is not None and room in targets:
                return (0, self._rng.random())
            best = min(distances[r].get(key, UNREACHABLE) for r in targets)
            return (best + 1, self._rng.random())

        best_option = min(reachable, key=score)
        return [position_key(p) for p in best_option.path]

    def _suggestion(self, view: PlayerView, book: Notebook) -> tuple[str, str]:
        return (
            self._probe(SUSPECT_IDS, book, view.me.hand),
            self._probe(WEAPON_IDS, book, view.me.hand),
        )

    def _probe(self, group: Sequence[str], book: Notebook, hand: Sequence[str]) -> str:
        candidates = book.envelope_candidates(group)
        if len(candidates) == 1 and self._style.chained_deduction:
            # Solved group: naming an own card keeps others from answering with it.
            own = [c for c in group if c in hand]
            if own:
                return self._rng.choice(own)
        unknown_holders = [c for c in candidates if book.holder(c) is None]
        return self._rng.choice(unknown_holders or candidates or list(group))

    def _card_to_show(
        self, view: PlayerView, events: Sequence[EventView], options: Sequence[str]
    ) -> str:
        suggester = view.refutation.suggester_id if view.refutation else None
        shown_to: dict[str, set[str]] = {}
        for event in events:
            if event.type == "CardRevealed" and event.data["refuter_id"] == view.me.player_id:
                shown_to.setdefault(event.data["card_id"], set()).add(event.data["suggester_id"])
        # Repeat what this suggester already saw, else something already public-ish.
        for card in options:
            if suggester is not None and suggester in shown_to.get(card, set()):
                return card
        already = [c for c in options if c in shown_to]
        return self._rng.choice(already or list(options))

    # -- helpers ---------------------------------------------------------------------------
    @staticmethod
    def _room_here(view: PlayerView) -> str | None:
        if view.board is None or view.me.suspect_id is None:
            return None
        position = view.board.pawns.get(view.me.suspect_id)
        return position.room if position is not None and position.kind == "room" else None

    @staticmethod
    def _locked_room(view: PlayerView) -> str | None:
        """The room the bot is leaving; reachable already excludes re-entering it."""
        return view.turn.started_in_room if view.turn is not None else None


def brain_for(difficulty: str, rng: random.Random | None = None) -> BotBrain:
    return DeductionBrain(EASY if difficulty == "facil" else NORMAL, rng)


__all__ = ["GROUPS", "BotBrain", "BotCommand", "DeductionBrain", "brain_for", "room_distances"]
