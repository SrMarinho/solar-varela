"""The end-of-match report agrees with the event log it was built from."""

from __future__ import annotations

import random
from collections import Counter

import pytest

from solar_varela.application.bots.brain import brain_for
from solar_varela.application.report.builder import build_report
from solar_varela.domain import commands as c
from solar_varela.domain.catalog import ALL_CARD_IDS
from solar_varela.domain.systems.accusation import envelope
from tests.application.test_bot_play import bot_match, play
from tests.domain.helpers import started
from tests.domain.test_turn_rules import _wrong_accusation


@pytest.mark.parametrize("seed", range(4))
def test_report_matches_a_full_bot_match(seed: int) -> None:
    game = bot_match(2 + seed, "normal", seed)
    brains = {pid: brain_for("normal", random.Random(seed)) for pid in game.state.turn_order}
    play(game, brains)
    report = build_report(game.state, game.log)
    types = Counter(r.event.type for r in game.log)

    summary = report.summary
    assert summary.turns == types["TurnStarted"]
    assert summary.suggestions == types["SuggestionMade"]
    assert summary.unrefuted == types["SuggestionUnrefuted"]
    assert summary.accusations_right == 1 and summary.accusations_wrong == 0
    assert sum(p.turns for p in report.players) == summary.turns
    assert sum(p.cards_shown for p in report.players) == types["CardShown"]
    assert sum(p.cards_received for p in report.players) == types["CardShown"]
    assert sum(p.could_not_refute for p in report.players) == types["PlayerCouldNotRefute"]

    winner = next(p for p in report.players if p.winner)
    assert winner.player_id == report.winner_id and winner.accusation == "certa"
    assert (report.envelope.suspect_id, report.envelope.weapon_id, report.envelope.room_id) == (
        envelope(game.state)
    )

    # Hands, public cards and the envelope cover the deck exactly once.
    dealt = [card for p in report.players for card in p.hand]
    deck = dealt + report.public_cards + list(envelope(game.state))
    assert sorted(deck) == sorted(ALL_CARD_IDS)

    ids = {p.player_id for p in report.players}
    assert {h.player_id for h in report.highlights} <= ids
    assert report.timeline[0].kind == "start" and report.timeline[-1].kind == "won"
    for found in report.envelope_discovery:
        if found.first_suggested_turn is not None:
            assert 1 <= found.first_suggested_turn <= summary.turns


def test_match_without_a_winner() -> None:
    game = started(3)
    for _ in range(3):
        player = game.active
        game.run(c.OpenAccusation, player)
        game.run(c.ConfirmAccusation, player, **_wrong_accusation(game))
    report = build_report(game.state, game.log)
    assert report.winner_id is None
    assert report.summary.accusations_wrong == 3
    assert all(p.accusation == "errada" for p in report.players)
    assert report.timeline[-1].kind == "no_winner"
