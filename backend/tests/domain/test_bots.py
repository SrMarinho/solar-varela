from __future__ import annotations

import pytest

from solar_varela.domain import commands as c
from solar_varela.domain.components import PlayerState
from solar_varela.domain.errors import DomainError, ErrorCode
from solar_varela.domain.state import MatchPhase
from tests.domain.helpers import Game, lobby, started


def bots(game: Game) -> list[str]:
    return [p.player_id for p in game.state.players() if game.state.is_bot(p.player_id)]


class TestLobbyBots:
    def test_host_adds_ready_bot_with_free_suspect(self) -> None:
        game = lobby(1)
        game.run(c.PickSuspect, "p1", suspect_id="celeste")
        events = game.run(c.AddBot, "p1", difficulty="normal")
        assert game.types(events) == ["BotJoined", "SuspectPicked", "ReadyChanged"]
        (bot,) = bots(game)
        seat = game.state.lobby_seat(bot)
        assert seat.ready and seat.suspect_id not in (None, "celeste")
        assert game.state.player(bot).name.startswith("Bot · ")

    def test_only_host_adds_and_removes(self) -> None:
        game = lobby(2)
        with pytest.raises(DomainError) as info:
            game.run(c.AddBot, "p2", difficulty="facil")
        assert info.value.code is ErrorCode.NOT_HOST
        game.run(c.AddBot, "p1", difficulty="facil")
        (bot,) = bots(game)
        with pytest.raises(DomainError):
            game.run(c.RemoveBot, "p2", bot_id=bot)
        game.run(c.RemoveBot, "p1", bot_id=bot)
        assert bots(game) == []

    def test_people_cannot_be_removed_as_bots(self) -> None:
        game = lobby(2)
        with pytest.raises(DomainError):
            game.run(c.RemoveBot, "p1", bot_id="p2")

    def test_unknown_difficulty_and_full_room(self) -> None:
        game = lobby(1)
        with pytest.raises(DomainError):
            game.run(c.AddBot, "p1", difficulty="impossivel")
        for _ in range(5):
            game.run(c.AddBot, "p1", difficulty="normal")
        with pytest.raises(DomainError) as info:
            game.run(c.AddBot, "p1", difficulty="normal")
        assert info.value.code is ErrorCode.LOBBY_FULL

    def test_host_with_bots_can_start(self) -> None:
        game = lobby(1)
        game.run(c.PickSuspect, "p1", suspect_id="celeste")
        game.run(c.SetReady, "p1", ready=True)
        game.run(c.AddBot, "p1", difficulty="normal")
        game.run(c.AddBot, "p1", difficulty="facil")
        game.run(c.StartMatch, "p1")
        assert game.state.phase is MatchPhase.EM_ANDAMENTO
        assert len(game.state.turn_order) == 3

    def test_last_person_leaving_closes_a_room_of_bots(self) -> None:
        game = lobby(2)
        game.run(c.AddBot, "p1", difficulty="normal")
        game.run(c.LeaveMatch, "p1")
        assert game.state.host_id == "p2"  # never a bot
        events = game.run(c.LeaveMatch, "p2")
        assert "MatchClosed" in game.types(events)


class TestTakeover:
    def test_requires_the_room_option(self) -> None:
        game = started(3)
        with pytest.raises(DomainError):
            game.run(c.TakeOverPlayer, c.SYSTEM_PLAYER, target_id="p2")

    def test_bot_plays_for_away_player_until_they_act(self) -> None:
        game = started(3, bot_on_disconnect=True)
        game.state.status("p2").state = PlayerState.AUSENTE
        game.run(c.TakeOverPlayer, c.SYSTEM_PLAYER, target_id="p2")
        control = game.state.bot_of("p2")
        assert control is not None and control.takeover
        assert game.state.status("p2").state is PlayerState.ATIVO
        assert not game.state.is_bot("p2")

        # A bot acting for the seat keeps control...
        game.set_active("p2")
        game.run(c.RollDice, "p2", by_bot=True)
        assert game.state.bot_of("p2") is not None
        # ...the person acting takes it back.
        events = game.run(c.EndTurn, "p2")
        assert "PlayerResumedControl" in game.types(events)
        assert game.state.bot_of("p2") is None

    def test_return_from_away_reclaims_the_seat(self) -> None:
        game = started(3, bot_on_disconnect=True)
        game.run(c.TakeOverPlayer, c.SYSTEM_PLAYER, target_id="p3")
        assert game.engine.affordances(game.state, "p3").can_return_from_away
        events = game.run(c.ReturnFromAway, "p3")
        assert game.types(events) == ["PlayerResumedControl"]

    def test_system_resume(self) -> None:
        game = started(3, bot_on_disconnect=True)
        game.run(c.TakeOverPlayer, c.SYSTEM_PLAYER, target_id="p3")
        game.run(c.ResumeControl, c.SYSTEM_PLAYER, target_id="p3")
        assert game.state.bot_of("p3") is None
        with pytest.raises(DomainError):
            game.run(c.ResumeControl, c.SYSTEM_PLAYER, target_id="p3")


class TestHandOver:
    def test_player_hands_seat_to_bot_and_takes_it_back(self) -> None:
        game = started(3)
        assert game.engine.affordances(game.state, "p2").can_hand_over_to_bot
        events = game.run(c.HandOverToBot, "p2")
        assert game.types(events) == ["BotTookOver"]
        control = game.state.bot_of("p2")
        assert control is not None and control.voluntary and control.takeover
        assert not game.engine.affordances(game.state, "p2").can_hand_over_to_bot
        with pytest.raises(DomainError):
            game.run(c.HandOverToBot, "p2")
        game.run(c.ReturnFromAway, "p2")
        assert game.state.bot_of("p2") is None

    def test_not_in_the_lobby(self) -> None:
        game = lobby(3)
        with pytest.raises(DomainError):
            game.run(c.HandOverToBot, "p1")
