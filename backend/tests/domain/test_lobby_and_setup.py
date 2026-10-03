from __future__ import annotations

import pytest

from solar_varela.domain import commands as c
from solar_varela.domain.board import BOARD, is_room
from solar_varela.domain.catalog import SUSPECTS
from solar_varela.domain.components import CardPlace, Position
from solar_varela.domain.errors import DomainError, ErrorCode
from solar_varela.domain.state import MatchPhase, TurnState

from .helpers import PLAYERS, lobby, started


def expect_error(code: ErrorCode, fn, *args, **kwargs) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(DomainError) as info:
        fn(*args, **kwargs)
    assert info.value.code is code


class TestLobby:
    def test_suspect_cannot_be_taken_twice(self) -> None:
        game = lobby(3)
        game.run(c.PickSuspect, "p1", suspect_id="celeste")
        expect_error(ErrorCode.SUSPECT_TAKEN, game.run, c.PickSuspect, "p2", suspect_id="celeste")

    def test_unknown_suspect(self) -> None:
        game = lobby(3)
        expect_error(ErrorCode.UNKNOWN_SUSPECT, game.run, c.PickSuspect, "p1", suspect_id="x")

    def test_ready_requires_suspect(self) -> None:
        game = lobby(3)
        expect_error(ErrorCode.NO_SUSPECT, game.run, c.SetReady, "p1", ready=True)

    def test_only_host_starts(self) -> None:
        game = lobby(3)
        expect_error(ErrorCode.NOT_HOST, game.run, c.StartMatch, "p2")

    def test_needs_three_players(self) -> None:
        game = lobby(2)
        expect_error(ErrorCode.NOT_ENOUGH_PLAYERS, game.run, c.StartMatch, "p1")

    def test_needs_everyone_ready(self) -> None:
        game = lobby(3)
        game.run(c.PickSuspect, "p1", suspect_id="celeste")
        game.run(c.SetReady, "p1", ready=True)
        expect_error(ErrorCode.NOT_ALL_READY, game.run, c.StartMatch, "p1")

    def test_lobby_full(self) -> None:
        game = lobby(6)
        expect_error(ErrorCode.LOBBY_FULL, game.run, c.JoinLobby, "p7", name="Sete")

    def test_invalid_name(self) -> None:
        game = lobby(1)
        expect_error(ErrorCode.NOT_ALLOWED, game.run, c.JoinLobby, "p2", name="   ")
        expect_error(ErrorCode.NOT_ALLOWED, game.run, c.JoinLobby, "p2", name="x" * 25)

    def test_settings_validation_and_host_only(self) -> None:
        game = lobby(3)
        expect_error(ErrorCode.NOT_HOST, game.run, c.UpdateSettings, "p2", settings={})
        expect_error(
            ErrorCode.INVALID_SETTINGS, game.run, c.UpdateSettings, "p1", settings={"turn_timer": 5}
        )
        expect_error(
            ErrorCode.INVALID_SETTINGS, game.run, c.UpdateSettings, "p1", settings={"hack": True}
        )
        game.run(c.UpdateSettings, "p1", settings={"turn_timer": None})
        assert game.state.settings.turn_timer is None

    def test_host_leaving_transfers_host(self) -> None:
        game = lobby(3)
        game.run(c.LeaveMatch, "p1")
        assert game.state.host_id == "p2"

    def test_outsider_cannot_act(self) -> None:
        game = lobby(3)
        expect_error(ErrorCode.NOT_IN_MATCH, game.run, c.PickSuspect, "zz", suspect_id="bento")

    def test_cannot_join_started_match(self) -> None:
        game = started(3)
        expect_error(ErrorCode.MATCH_STARTED, game.run, c.JoinLobby, "p9", name="Late")


class TestSetup:
    @pytest.mark.parametrize(
        ("players", "per_player", "public"), [(3, 6, 0), (4, 4, 2), (5, 3, 3), (6, 3, 0)]
    )
    def test_distribution(self, players: int, per_player: int, public: int) -> None:
        game = started(players)
        state = game.state
        assert state.phase is MatchPhase.EM_ANDAMENTO
        for player in PLAYERS[:players]:
            assert len(state.hand(player)) == per_player
        assert len(state.cards_at(CardPlace.PUBLIC)) == public
        assert len(state.cards_at(CardPlace.ENVELOPE)) == 3

    def test_pawns_start_on_their_tiles_and_weapons_in_distinct_rooms(self) -> None:
        state = started(4).state
        for suspect in SUSPECTS:
            assert state.pawn_pos(suspect.id) == BOARD.start_tile(suspect.start)
        weapon_rooms = [
            state.world.get(state.weapon_entity(w), Position).pos
            for w in ("abridor", "arsenico", "revolver", "cordao", "estatueta", "bengala")
        ]
        assert all(is_room(p) for p in weapon_rooms)
        assert len(set(weapon_rooms)) == 6

    def test_turn_order_follows_seats_from_first_player(self) -> None:
        state = started(5, seed=3).state
        order = state.turn_order
        first = PLAYERS.index(order[0])
        assert list(order) == [PLAYERS[(first + i) % 5] for i in range(5)]
        assert state.turn is not None
        assert state.turn.active_player_id == order[0]
        assert state.turn.state is TurnState.ESCOLHENDO_MOVIMENTO

    def test_setup_is_deterministic_per_seed(self) -> None:
        a = started(4, seed=11).state
        b = started(4, seed=11).state
        assert a.to_dict() == b.to_dict()
