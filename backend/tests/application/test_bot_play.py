"""Bots play whole matches through the public projection only."""

from __future__ import annotations

import dataclasses
import random

import pytest

from solar_varela.application.bots.brain import BotBrain, brain_for, room_distances
from solar_varela.application.bots.knowledge import (
    ENVELOPE,
    Mark,
    Notebook,
    OneOf,
    collect_one_ofs,
    resolve,
)
from solar_varela.application.projection.projector import Projector
from solar_varela.application.projection.view import EventView
from solar_varela.domain import commands as c
from solar_varela.domain.board import BOARD
from solar_varela.domain.catalog import ROOM_IDS, SUSPECT_IDS, WEAPON_IDS
from solar_varela.domain.state import MatchPhase
from solar_varela.domain.systems.accusation import envelope
from tests.domain.helpers import Game, lobby

MAX_STEPS = 6000


def bot_match(bots: int, difficulty: str, seed: int, mode: str = "classico") -> Game:
    game = lobby(1, seed=seed, mode=mode)
    game.run(c.PickSuspect, "p1", suspect_id="celeste")
    game.run(c.SetReady, "p1", ready=True)
    for _ in range(bots):
        game.run(c.AddBot, "p1", difficulty=difficulty)
    game.run(c.StartMatch, "p1")
    return game


def play(game: Game, brains: dict[str, BotBrain]) -> int:
    """Let every seat be driven by a brain (the host as if a person). Returns steps."""
    projector = Projector(game.engine)
    for step in range(MAX_STEPS):
        if game.state.phase is not MatchPhase.EM_ANDAMENTO:
            return step
        refutation = game.state.refutation
        seat = refutation.refuter_id if refutation is not None else game.active
        view = projector.view(game.state, seat, "ABCDEF", game.now, {})
        events = projector.events(game.state, game.log, seat)
        command = brains[seat].decide(view, events)
        assert command is not None, f"{seat} had nothing to do at {game.state.turn}"
        domain = command.to_domain(seat, game.now)
        if game.state.is_bot(seat):
            domain = dataclasses.replace(domain, by_bot=True)
        game.state, recorded = game.engine.execute(game.state, domain)
        game.log.extend(recorded)
        game.now += 1
    raise AssertionError("match did not finish")


@pytest.mark.parametrize("mode", ["classico", "habilidades"])
@pytest.mark.parametrize("difficulty", ["normal", "facil"])
@pytest.mark.parametrize("seed", range(8))
def test_bots_finish_matches_and_never_accuse_wrongly(
    difficulty: str, seed: int, mode: str
) -> None:
    game = bot_match(2 + seed % 4, difficulty, seed, mode)
    solution = envelope(game.state)
    brains = {pid: brain_for(difficulty, random.Random(seed)) for pid in game.state.turn_order}
    play(game, brains)
    assert game.state.phase is MatchPhase.FINALIZADA
    assert game.state.outcome is not None and game.state.outcome.winner_id is not None
    types = [r.event.type for r in game.log]
    assert "AccusationFailed" not in types
    won = next(r.event for r in game.log if r.event.type == "MatchWon")
    assert (won.suspect_id, won.weapon_id, won.room_id) == solution  # type: ignore[attr-defined]


def test_normal_bots_usually_beat_easy_ones_on_speed() -> None:
    turns = {}
    for difficulty in ("normal", "facil"):
        total = 0
        for seed in range(6):
            game = bot_match(3, difficulty, seed)
            brains = {
                pid: brain_for(difficulty, random.Random(seed)) for pid in game.state.turn_order
            }
            play(game, brains)
            total += sum(1 for r in game.log if r.event.type == "TurnStarted")
        turns[difficulty] = total
    assert turns["normal"] <= turns["facil"]


class TestNotebook:
    def columns(self) -> Notebook:
        return Notebook(columns=("a", "b", "c"))

    def test_one_of_narrows_to_the_last_possible_card(self) -> None:
        book = self.columns()
        book.set("celeste", "b", Mark.NAO_TEM)
        book.set("corda", "b", Mark.NAO_TEM)
        resolve(book, [OneOf("b", ("celeste", "corda", "biblioteca"))])
        assert book.get("biblioteca", "b") is Mark.TEM
        assert book.get("biblioteca", ENVELOPE) is Mark.NAO_TEM
        assert book.pending == []

    def test_card_nobody_holds_is_in_the_envelope(self) -> None:
        book = self.columns()
        for column in ("a", "b", "c"):
            book.set(WEAPON_IDS[0], column, Mark.NAO_TEM)
        resolve(book)
        assert book.get(WEAPON_IDS[0], ENVELOPE) is Mark.TEM

    def test_group_elimination_and_solution(self) -> None:
        book = self.columns()
        for group, keep in ((SUSPECT_IDS, 0), (WEAPON_IDS, 1), (ROOM_IDS, 2)):
            for card in group:
                if card != group[keep]:
                    book.set(card, ENVELOPE, Mark.NAO_TEM)
        resolve(book)
        assert book.solution() == (SUSPECT_IDS[0], WEAPON_IDS[1], ROOM_IDS[2])

    def test_full_hand_holds_nothing_else(self) -> None:
        book = self.columns()
        book.set(SUSPECT_IDS[0], "a", Mark.TEM)
        resolve(book, hand_sizes={"a": 1})
        assert book.get(WEAPON_IDS[0], "a") is Mark.NAO_TEM


def test_a_card_shown_under_smoke_says_nothing_about_the_last_known_trio() -> None:
    def event(kind: str, **data: object) -> EventView:
        return EventView(version=1, at=0.0, type=kind, data=data, private=False, text=None)

    trio = {"suspect_id": SUSPECT_IDS[0], "weapon_id": WEAPON_IDS[0], "room_id": ROOM_IDS[0]}
    events = [
        event("SuggestionMade", player_id="a", **trio),
        event("CardShown", refuter_id="b", suggester_id="a"),
        event("SuggestionHidden", player_id="c"),
        event("CardShown", refuter_id="d", suggester_id="c"),
    ]
    assert [o.player for o in collect_one_ofs(events, "me")] == ["b"]


def test_bots_use_abilities() -> None:
    used = 0
    for seed in range(4):
        game = bot_match(3, "normal", seed, "habilidades")
        brains = {pid: brain_for("normal", random.Random(seed)) for pid in game.state.turn_order}
        play(game, brains)
        used += sum(1 for r in game.log if r.event.type == "AbilityUsed")
    assert used > 0


def test_every_room_is_reachable_from_every_tile() -> None:
    distances = room_distances()
    for room in ROOM_IDS:
        assert BOARD.tiles <= set(distances[room])
