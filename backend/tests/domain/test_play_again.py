import pytest

from solar_varela.application.projection.projector import Projector
from solar_varela.domain import commands as c
from solar_varela.domain.catalog import SUSPECT_IDS
from solar_varela.domain.components import CardPlace, KnownEnvelope, SeenCards
from solar_varela.domain.errors import DomainError
from solar_varela.domain.state import MatchPhase, MatchState
from solar_varela.domain.systems.accusation import envelope

from .helpers import lobby, started


def win(game):
    player = game.active
    solution = envelope(game.state)
    game.run(c.OpenAccusation, player)
    game.run(
        c.ConfirmAccusation,
        player,
        suspect_id=solution[0],
        weapon_id=solution[1],
        room_id=solution[2],
    )


def test_play_again_preserves_room_and_clears_previous_game():
    game = started(4, turn_timer=None, refute_timer=60)
    players = game.state.players()
    suspects = {p.player_id: game.state.suspect_of(p.player_id) for p in players}
    settings = game.state.settings.to_dict()
    win(game)
    game.run(c.PlayAgain, "p2")
    state = game.state
    assert state.phase == MatchPhase.LOBBY
    assert state.match_id == "m1"
    assert state.host_id == "p1"
    assert state.players() == players
    assert state.settings.to_dict() == settings
    assert state.turn is state.refutation is state.outcome is None
    assert state.turn_order == ()
    assert state.cards_at(CardPlace.ENVELOPE) == []
    for player in players:
        pid = player.player_id
        assert state.suspect_of(pid) == suspects[pid]
        assert not state.lobby_seat(pid).ready
        assert state.hand(pid) == []
        assert not state.world.has(state.player_entity(pid), KnownEnvelope)
        assert state.world.get(state.player_entity(pid), SeenCards) == SeenCards()
        game.run(c.SetReady, pid, ready=True)
    game.run(c.StartMatch, "p1")
    assert game.state.turn.number == 1
    assert len(game.state.hand("p1")) == 4
    visible = Projector(game.engine).events(game.state, game.log, "p1")
    assert all(e.version >= game.state.round_start_version for e in visible)
    assert sum(e.type == "MatchStarted" for e in visible) == 1
    win(game)
    rebuilt = game.engine.replay(
        MatchState(match_id="m1", seed=7, created_at=0), (r.event for r in game.log)
    )
    assert rebuilt.to_dict() == game.state.to_dict()
    assert MatchState.from_dict(rebuilt.to_dict()).to_dict() == rebuilt.to_dict()


def test_play_again_preserves_bots_and_returns_human_control():
    game = lobby(1)
    game.run(c.AddBot, "p1", difficulty="normal")
    game.run(c.AddBot, "p1", difficulty="normal")
    free = next(s for s in SUSPECT_IDS if game.state.controller_of(s) is None)
    game.run(c.PickSuspect, "p1", suspect_id=free)
    game.run(c.SetReady, "p1", ready=True)
    game.run(c.StartMatch, "p1")
    game.run(c.HandOverToBot, "p1")
    bots = {
        p.player_id: game.state.bot_of(p.player_id)
        for p in game.state.players()
        if game.state.is_bot(p.player_id)
    }
    win(game)
    game.run(c.PlayAgain, "p1")
    assert game.state.bot_of("p1") is None
    for pid, bot in bots.items():
        assert game.state.bot_of(pid) == bot
        assert game.state.lobby_seat(pid).ready


@pytest.mark.parametrize("factory", [lobby, started])
def test_play_again_requires_finished_game(factory):
    game = factory()
    with pytest.raises(DomainError):
        game.run(c.PlayAgain, "p1")


def test_play_again_rejects_non_member():
    game = started()
    win(game)
    with pytest.raises(DomainError):
        game.run(c.PlayAgain, "outsider")
