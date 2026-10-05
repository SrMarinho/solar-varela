"""What a bot can deduce, built only from its own projected view and visible events.

Port of the web notebook (``clients/web/src/domain/notebook.ts``) so a bot reasons
exactly like the detective notebook a person sees: never from hidden state.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from solar_varela.application.projection.view import EventView, PlayerView
from solar_varela.domain.catalog import ROOM_IDS, SUSPECT_IDS, WEAPON_IDS

ENVELOPE = "envelope"
GROUPS: tuple[tuple[str, ...], ...] = (SUSPECT_IDS, WEAPON_IDS, ROOM_IDS)
ALL_CARDS: tuple[str, ...] = (*SUSPECT_IDS, *WEAPON_IDS, *ROOM_IDS)
MAX_PASSES = 20


class Mark(StrEnum):
    TEM = "tem"
    NAO_TEM = "nao_tem"


@dataclass(frozen=True, slots=True)
class OneOf:
    """``player`` holds at least one of ``cards`` (a card shown to someone else)."""

    player: str
    cards: tuple[str, ...]


@dataclass(slots=True)
class Notebook:
    columns: tuple[str, ...]
    grid: dict[str, dict[str, Mark]] = field(default_factory=dict)
    pending: list[OneOf] = field(default_factory=list)

    def get(self, card: str, column: str) -> Mark | None:
        return self.grid.get(card, {}).get(column)

    def set(self, card: str, column: str, mark: Mark) -> None:
        self.grid.setdefault(card, {})[column] = mark

    def fill(self, card: str, column: str, mark: Mark) -> bool:
        if self.get(card, column) is not None:
            return False
        self.set(card, column, mark)
        return True

    # -- questions a brain asks ------------------------------------------------------
    def envelope_candidates(self, group: Sequence[str]) -> list[str]:
        """Cards of ``group`` that may still be in the envelope (known ones first)."""
        known = [c for c in group if self.get(c, ENVELOPE) is Mark.TEM]
        if known:
            return known
        return [c for c in group if self.get(c, ENVELOPE) is not Mark.NAO_TEM]

    def solution(self) -> tuple[str, str, str] | None:
        picks = [self.envelope_candidates(group) for group in GROUPS]
        if all(len(p) == 1 for p in picks):
            return picks[0][0], picks[1][0], picks[2][0]
        return None

    def holder(self, card: str) -> str | None:
        return next((c for c in self.columns if self.get(card, c) is Mark.TEM), None)


def derive_marks(view: PlayerView, events: Iterable[EventView]) -> Notebook:
    """Direct facts (GDD 3.10): own hand, public cards, shown cards, failed refutations."""
    me = view.me.player_id
    columns = tuple(view.turn_order)
    book = Notebook(columns=columns)
    everyone = (*columns, ENVELOPE)
    for card in view.public_cards:
        for column in everyone:
            book.set(card, column, Mark.NAO_TEM)
    for card in view.me.hand:
        _place(book, card, me)
    for seen in view.me.seen_cards:
        if seen.from_player_id:
            _place(book, seen.card_id, seen.from_player_id)
        else:
            # Shown by an ability with no owner named: only "not in the envelope".
            book.set(seen.card_id, ENVELOPE, Mark.NAO_TEM)
    if view.me.envelope is not None:
        solved = view.me.envelope
        for card in (solved.suspect_id, solved.weapon_id, solved.room_id):
            _place(book, card, ENVELOPE)
    _failed_refutations(book, events)
    _ability_answers(book, events)
    return book


def _ability_answers(book: Notebook, events: Iterable[EventView]) -> None:
    """Private answers of the "Habilidades" mode (questions, hand profiles, theories)."""
    for event in events:
        learn = _ANSWERS.get(event.type)
        if learn is not None:
            learn(book, event.data)


def _not_held(book: Notebook, card: str, column: str) -> None:
    if book.get(card, column) is not Mark.TEM:
        book.set(card, column, Mark.NAO_TEM)


def _query(book: Notebook, data: Mapping[str, Any]) -> None:
    card, about = data["card_id"], data["about_player_id"]
    if not card:
        return
    if about:
        if data["answer"]:
            _place(book, card, about)
        else:
            _not_held(book, card, about)
    elif not data["answer"]:
        # Boato na festa: no one at the table holds it.
        for column in book.columns:
            _not_held(book, card, column)


def _located(book: Notebook, data: Mapping[str, Any]) -> None:
    _place(book, data["card_id"], data["holder_id"] or ENVELOPE)


def _profiled(book: Notebook, data: Mapping[str, Any]) -> None:
    counts = (data["suspects"], data["weapons"], data["rooms"])
    for group, count in zip(GROUPS, counts, strict=True):
        if count == 0:
            for card in group:
                book.set(card, data["about_player_id"], Mark.NAO_TEM)


def _theory(book: Notebook, data: Mapping[str, Any]) -> None:
    if data["hits"] not in (0, 3):
        return
    for card in (data["suspect_id"], data["weapon_id"], data["room_id"]):
        if data["hits"] == 3:
            _place(book, card, ENVELOPE)
        else:
            book.set(card, ENVELOPE, Mark.NAO_TEM)


_ANSWERS: dict[str, Callable[[Notebook, Mapping[str, Any]], None]] = {
    "QueryAnswered": _query,
    "CardLocated": _located,
    "HandProfiled": _profiled,
    "TheoryScored": _theory,
}


def _failed_refutations(book: Notebook, events: Iterable[EventView]) -> None:
    """Whoever could not refute holds none of the three suggested cards."""
    suggestion: tuple[str, str, str] | None = None
    for event in events:
        data = event.data
        if event.type == "SuggestionHidden":
            # Cortina de fumaça: whoever passes now says nothing about a known trio.
            suggestion = None
        elif event.type == "SuggestionMade":
            suggestion = (data["suspect_id"], data["weapon_id"], data["room_id"])
        elif event.type == "RefutersKnown" and suggestion is not None:
            able = set(data["refuter_ids"])
            for column in book.columns:
                if column == data["player_id"] or column in able:
                    continue
                for card in suggestion:
                    _not_held(book, card, column)
        elif event.type == "PlayerCouldNotRefute" and suggestion is not None:
            for card in suggestion:
                if book.get(card, data["player_id"]) is not Mark.TEM:
                    book.set(card, data["player_id"], Mark.NAO_TEM)


def _place(book: Notebook, card: str, where: str) -> None:
    """``card`` is known to be at ``where`` (a player or the envelope) and nowhere else."""
    for column in (*book.columns, ENVELOPE):
        book.set(card, column, Mark.TEM if column == where else Mark.NAO_TEM)


def collect_one_ofs(events: Iterable[EventView], me: str) -> list[OneOf]:
    result: list[OneOf] = []
    suggestion: tuple[str, str, str] | None = None
    for event in events:
        data = event.data
        if event.type == "SuggestionHidden":
            # Cortina de fumaça: the card shown answers a trio nobody else saw.
            suggestion = None
        elif event.type == "SuggestionMade":
            suggestion = (data["suspect_id"], data["weapon_id"], data["room_id"])
        elif event.type == "CardShown" and suggestion is not None:
            refuter = data["refuter_id"]
            if data["suggester_id"] != me and refuter != me:
                result.append(OneOf(player=refuter, cards=suggestion))
    return result


def resolve(
    book: Notebook,
    one_ofs: Sequence[OneOf] = (),
    hand_sizes: Mapping[str, int] | None = None,
) -> Notebook:
    """Chain deductions until nothing changes (same rules as the web notebook)."""
    sizes = hand_sizes or {}
    pending = list(one_ofs)
    for _ in range(MAX_PASSES):
        changed = _holders(book) | _groups(book)
        pending, narrowed = _one_ofs(book, pending)
        changed |= narrowed | _full_hands(book, sizes)
        if not changed:
            break
    book.pending = pending
    return book


def _holders(book: Notebook) -> bool:
    """A held card is nowhere else; a card nobody holds is in the envelope."""
    changed = False
    for card in ALL_CARDS:
        holder = book.holder(card)
        if holder is not None:
            for column in (*book.columns, ENVELOPE):
                if column != holder:
                    changed |= book.fill(card, column, Mark.NAO_TEM)
        elif all(book.get(card, c) is Mark.NAO_TEM for c in book.columns):
            changed |= book.fill(card, ENVELOPE, Mark.TEM)
        if book.get(card, ENVELOPE) is Mark.TEM:
            for column in book.columns:
                changed |= book.fill(card, column, Mark.NAO_TEM)
    return changed


def _groups(book: Notebook) -> bool:
    """The only envelope candidate left in a group is in the envelope."""
    changed = False
    for group in GROUPS:
        still_open = [c for c in group if book.get(c, ENVELOPE) is not Mark.NAO_TEM]
        if len(still_open) == 1:
            changed |= book.fill(still_open[0], ENVELOPE, Mark.TEM)
    return changed


def _one_ofs(book: Notebook, pending: list[OneOf]) -> tuple[list[OneOf], bool]:
    """ "One of {A,B,C}" with a single possible card left resolves to that card."""
    changed = False
    remaining: list[OneOf] = []
    for constraint in pending:
        player = constraint.player
        if any(book.get(c, player) is Mark.TEM for c in constraint.cards):
            continue
        possible = [c for c in constraint.cards if book.get(c, player) is not Mark.NAO_TEM]
        if len(possible) == 1:
            changed |= book.fill(possible[0], player, Mark.TEM)
            continue
        remaining.append(constraint)
    return remaining, changed


def _full_hands(book: Notebook, sizes: Mapping[str, int]) -> bool:
    """A player whose known cards fill the hand holds nothing else."""
    changed = False
    for column in book.columns:
        size = sizes.get(column, 0)
        if size and sum(1 for c in ALL_CARDS if book.get(c, column) is Mark.TEM) >= size:
            for card in ALL_CARDS:
                changed |= book.fill(card, column, Mark.NAO_TEM)
    return changed
