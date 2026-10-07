"""Spectators: watch a room without a seat; the host may watch a table of bots."""

from __future__ import annotations

import json

import pytest

from solar_varela.application.projection.projector import Projector, redact, spectator_secrets
from solar_varela.domain import commands as c
from solar_varela.domain import events as ev
from solar_varela.domain.errors import DomainError, ErrorCode
from solar_varela.domain.state import MatchPhase, MatchState

from .helpers import Game, lobby, started


def expect(code: ErrorCode, game: Game, kind: type[c.Command], player: str, **kw: object) -> None:
    with pytest.raises(DomainError) as info:
        game.run(kind, player, **kw)
    assert info.value.code is code


def assert_no_answer(game: Game, projector: Projector, viewer: str) -> None:
    """Mid-match, the spectator sees neither the envelope nor any hand, and no private
    event they receive names a card from them."""
    view = projector.view(game.state, viewer, "X", game.now, {})
    assert view.watch is not None and view.watch.envelope is None
    assert all(p.hidden == len(game.state.hand(p.player_id)) for p in view.watch.players)
    shown = {card for p in view.watch.players for card in p.hand}
    secrets = spectator_secrets(game.state)
    assert not shown and len(secrets) == 3 + sum(p.hidden for p in view.watch.players)
    # Public events name pawns and rooms that share ids with cards; only private ones count.
    private = [e for e in projector.events(game.state, game.log, viewer) if e.private]
    dump = json.dumps([e.model_dump() for e in private])
    assert not any(f'"{card}"' in dump for card in secrets)


def bots_watched_by_host(bots: int = 3) -> Game:
    game = lobby(1, mode="habilidades")
    game.run(c.SetSpectating, "p1", spectating=True)
    for _ in range(bots):
        game.run(c.AddBot, "p1", difficulty="normal")
    return game


class TestJoining:
    def test_a_spectator_has_no_seat(self) -> None:
        game = lobby(3)
        game.run(c.JoinAsSpectator, "s1", name="Vó")
        assert game.state.is_spectator("s1") and not game.state.has_player("s1")
        assert len(game.state.players()) == 3
        expect(ErrorCode.NOT_ALLOWED, game, c.JoinAsSpectator, "s1", name="Vó")
        expect(ErrorCode.NOT_IN_MATCH, game, c.PickSuspect, "s1", suspect_id="celeste")

    def test_can_join_a_match_in_progress_but_never_plays(self) -> None:
        game = started(3)
        game.run(c.JoinAsSpectator, "s1", name="Vó")
        assert "s1" not in game.state.turn_order
        expect(ErrorCode.NOT_IN_MATCH, game, c.RollDice, "s1")

    def test_a_player_can_switch_to_watching_and_back(self) -> None:
        game = lobby(2)
        game.run(c.SetSpectating, "p2", spectating=True)
        assert game.state.is_spectator("p2") and not game.state.has_player("p2")
        game.run(c.SetSpectating, "p2", spectating=False)
        assert game.state.has_player("p2") and not game.state.is_spectator("p2")
        expect(ErrorCode.NOT_ALLOWED, game, c.SetSpectating, "p2", spectating=False)

    def test_spectators_survive_a_new_round(self) -> None:
        game = started(3)
        game.run(c.JoinAsSpectator, "s1", name="Vó")
        restored = MatchState.from_dict(game.state.to_dict())
        assert restored.spectators == {"s1": "Vó"}


class TestHostWatching:
    def test_host_starts_a_table_of_bots_and_keeps_hosting(self) -> None:
        game = bots_watched_by_host()
        assert game.engine.affordances(game.state, "p1").can_start
        game.run(c.StartMatch, "p1")
        assert game.state.phase is MatchPhase.EM_ANDAMENTO
        assert "p1" not in game.state.turn_order and game.state.host_id == "p1"

    def test_last_person_leaving_closes_the_room(self) -> None:
        game = bots_watched_by_host()
        game.run(c.StartMatch, "p1")
        game.run(c.LeaveMatch, "p1")
        assert game.state.phase is MatchPhase.ENCERRADA

    def test_host_role_passes_to_whoever_stays(self) -> None:
        game = lobby(1)
        game.run(c.SetSpectating, "p1", spectating=True)
        game.run(c.JoinAsSpectator, "s1", name="Vó")
        game.run(c.LeaveMatch, "p1")
        assert game.state.host_id == "s1"


class TestWhatTheyWatch:
    def test_full_view_of_a_table_of_bots(self) -> None:
        game = bots_watched_by_host()
        game.run(c.StartMatch, "p1")
        projector = Projector(game.engine)
        view = projector.view(game.state, "p1", "X", game.now, {})
        assert view.me.spectator and view.watch is not None and view.watch.full
        assert_no_answer(game, projector, "p1")
        events = projector.events(game.state, game.log, "p1")
        offers = [e for e in events if e.type == "AbilitiesOffered"]
        assert len(offers) == 3 and all(e.text and e.text.startswith("[") for e in offers)

    def test_only_the_public_table_when_people_play(self) -> None:
        game = started(3)
        game.run(c.JoinAsSpectator, "s1", name="Vó")
        projector = Projector(game.engine)
        view = projector.view(game.state, "s1", "X", game.now, {})
        assert view.watch is not None and not view.watch.full
        assert view.watch.envelope is None and not view.watch.players
        assert view.me.hand == []
        events = projector.events(game.state, game.log, "s1")
        assert not any(e.private for e in events)
        assert not any(e.type == "HandDealt" for e in events)

    def test_broadcast_mode_opens_the_table_with_people_seated(self) -> None:
        game = started(3, broadcast=True, mode="habilidades")
        game.run(c.JoinAsSpectator, "s1", name="Vó")
        projector = Projector(game.engine)
        view = projector.view(game.state, "s1", "X", game.now, {})
        assert view.settings.broadcast
        assert view.watch is not None and view.watch.full
        assert_no_answer(game, projector, "s1")
        events = projector.events(game.state, game.log, "s1")
        assert any(e.type == "HandDealt" for e in events)
        assert any(e.type == "AbilitiesOffered" for e in events)

    def test_a_card_shown_from_the_hidden_ones_stays_hidden(self) -> None:
        game = started(3, broadcast=True)
        secret = sorted(spectator_secrets(game.state))[0]
        shown = ev.CardRevealed(
            card_id=secret, refuter_id="p2", suggester_id="p1", turn=1, automatic=False, reason=""
        )
        event, named = redact(shown, spectator_secrets(game.state))
        assert named and event == shown

    def test_the_answer_opens_when_the_match_is_over(self) -> None:
        game = started(3, broadcast=True)
        game.state.phase = MatchPhase.FINALIZADA
        assert spectator_secrets(game.state) == frozenset()

    def test_broadcast_mode_never_opens_a_seated_players_view(self) -> None:
        def seen_by_p2(**settings: object) -> list[tuple[str, bool]]:
            game = started(3, **settings)
            projector = Projector(game.engine)
            assert projector.view(game.state, "p2", "X", game.now, {}).watch is None
            return [(e.type, e.private) for e in projector.events(game.state, game.log, "p2")]

        assert seen_by_p2(broadcast=True) == seen_by_p2(broadcast=False)


def test_a_dealt_hand_still_reads_its_size_to_spectators() -> None:
    game = started(3, broadcast=True)
    game.run(c.JoinAsSpectator, "s1", name="Vó")
    events = Projector(game.engine).events(game.state, game.log, "s1")
    dealt = [e for e in events if e.type == "HandDealt"]
    assert dealt and all(e.data["cards"] == [] for e in dealt)
    assert all(e.text and "0 cartas" not in e.text for e in dealt)
