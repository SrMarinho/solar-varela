from __future__ import annotations

import pytest

from solar_varela.domain import commands as c
from solar_varela.domain import events as ev
from solar_varela.domain.board import PATHFINDER, room_pos, tile
from solar_varela.domain.components import PlayerState
from solar_varela.domain.errors import DomainError, ErrorCode
from solar_varela.domain.state import MatchPhase, TurnState

from .helpers import Game, started


def expect_error(code: ErrorCode, fn, *args, **kwargs) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(DomainError) as info:
        fn(*args, **kwargs)
    assert info.value.code is code


def roll(game: Game, dice: tuple[int, int]) -> None:
    game.run(c.RollDice, game.active)
    assert game.state.turn is not None
    game.state.turn.dice = dice


def other_players(game: Game) -> list[str]:
    return [p for p in game.state.turn_order if p != game.active]


class TestMovement:
    def test_not_your_turn(self) -> None:
        game = started()
        expect_error(ErrorCode.NOT_YOUR_TURN, game.run, c.RollDice, other_players(game)[0])

    def test_roll_once(self) -> None:
        game = started()
        game.run(c.RollDice, game.active)
        expect_error(ErrorCode.INVALID_PHASE, game.run, c.RollDice, game.active)

    def test_move_along_corridor_ends_in_corridor(self) -> None:
        game = started()
        game.place_pawn(game.active, tile(7, 7))
        roll(game, (1, 2))
        game.run(c.MoveTo, game.active, path=(tile(7, 8), tile(8, 8), tile(8, 9)))
        assert game.state.turn is not None
        assert game.state.turn.state is TurnState.NO_CORREDOR

    def test_too_far_and_invalid_path(self) -> None:
        game = started()
        game.place_pawn(game.active, tile(7, 7))
        roll(game, (1, 1))
        expect_error(
            ErrorCode.TOO_FAR,
            game.run,
            c.MoveTo,
            game.active,
            path=(tile(7, 8), tile(8, 8), tile(8, 9)),
        )
        expect_error(ErrorCode.INVALID_PATH, game.run, c.MoveTo, game.active, path=(tile(9, 9),))
        expect_error(ErrorCode.INVALID_PATH, game.run, c.MoveTo, game.active, path=())

    def test_blocked_by_other_pawn(self) -> None:
        game = started()
        game.place_pawn(game.active, tile(7, 7))
        game.place_pawn(other_players(game)[0], tile(7, 8))
        roll(game, (1, 1))
        expect_error(
            ErrorCode.BLOCKED, game.run, c.MoveTo, game.active, path=(tile(7, 8), tile(7, 9))
        )

    def test_entering_room_ends_move_and_allows_suggestion(self) -> None:
        game = started()
        game.place_pawn(game.active, tile(3, 11))
        roll(game, (3, 3))
        game.run(c.MoveTo, game.active, path=(tile(3, 10), room_pos("cozinha")))
        assert game.state.turn is not None
        assert game.state.turn.state is TurnState.NO_COMODO
        assert game.engine.affordances(game.state, game.active).can_suggest

    def test_room_must_be_last_step(self) -> None:
        game = started()
        game.place_pawn(game.active, tile(3, 11))
        roll(game, (3, 3))
        expect_error(
            ErrorCode.INVALID_PATH,
            game.run,
            c.MoveTo,
            game.active,
            path=(tile(3, 7), room_pos("cozinha"), tile(8, 3)),
        )

    def test_cannot_reenter_starting_room(self) -> None:
        game = started()
        game.place_in_room(game.active, "biblioteca")
        roll(game, (3, 3))
        reachable = game.engine.affordances(game.state, game.active).reachable
        assert reachable is not None
        assert room_pos("biblioteca") not in reachable
        expect_error(
            ErrorCode.INVALID_PATH,
            game.run,
            c.MoveTo,
            game.active,
            path=(tile(21, 16), room_pos("biblioteca")),
        )

    def test_reachable_paths_are_valid(self) -> None:
        game = started()
        roll(game, (4, 5))
        state = game.state
        reachable = game.engine.affordances(state, game.active).reachable
        assert reachable
        start = state.pawn_pos(state.suspect_of(game.active))
        for path in reachable.values():
            assert PATHFINDER.validate(start, path, 9, set()) in (None, "BLOCKED")

    def test_secret_passage(self) -> None:
        game = started()
        game.place_in_room(game.active, "cozinha")
        affordances = game.engine.affordances(game.state, game.active)
        assert affordances.can_use_passage == "escritorio"
        game.run(c.UseSecretPassage, game.active)
        assert game.state.pawn_pos(game.state.suspect_of(game.active)) == room_pos("escritorio")

    def test_no_passage(self) -> None:
        game = started()
        game.place_in_room(game.active, "salao")
        expect_error(ErrorCode.NO_PASSAGE, game.run, c.UseSecretPassage, game.active)

    def test_stay_requires_transport(self) -> None:
        game = started()
        game.place_in_room(game.active, "salao")
        expect_error(ErrorCode.NOT_ALLOWED, game.run, c.StayInRoom, game.active)


class TestSuggestion:
    def setup_in_room(self, room: str = "salao") -> Game:
        game = started()
        game.place_pawn(game.active, tile(11, 10))
        roll(game, (1, 1))
        game.run(c.MoveTo, game.active, path=(room_pos(room),))
        return game

    def test_requires_room(self) -> None:
        game = started()
        game.place_pawn(game.active, tile(7, 7))
        roll(game, (1, 1))
        game.run(c.MoveTo, game.active, path=(tile(7, 8),))
        expect_error(
            ErrorCode.NOT_IN_ROOM,
            game.run,
            c.MakeSuggestion,
            game.active,
            suspect_id="bento",
            weapon_id="revolver",
        )

    def test_summons_pawn_and_weapon_and_grants_stay(self) -> None:
        game = self.setup_in_room()
        suggester = game.active
        target = other_players(game)[0]
        target_suspect = game.state.suspect_of(target)
        events = game.run(
            c.MakeSuggestion, suggester, suspect_id=target_suspect, weapon_id="revolver"
        )
        types = game.types(events)
        assert "PawnSummoned" in types
        assert game.state.pawn_pos(target_suspect) == room_pos("salao")
        weapon_pos = game.state.world.get(game.state.weapon_entity("revolver"), _position()).pos
        assert weapon_pos == room_pos("salao")

        _finish_refutation(game)
        game.run(c.EndTurn, suggester)
        while game.active != target:
            game.run(c.EndTurn, game.active)
        affordances = game.engine.affordances(game.state, target)
        assert affordances.can_stay
        game.run(c.StayInRoom, target)
        assert game.engine.affordances(game.state, target).can_suggest

    def test_one_suggestion_per_turn(self) -> None:
        game = self.setup_in_room()
        game.run(c.MakeSuggestion, game.active, suspect_id="bento", weapon_id="cordao")
        _finish_refutation(game)
        expect_error(
            ErrorCode.ALREADY_SUGGESTED,
            game.run,
            c.MakeSuggestion,
            game.active,
            suspect_id="bento",
            weapon_id="cordao",
        )

    def test_repeat_room_lock(self) -> None:
        game = self.setup_in_room()
        player = game.active
        game.run(c.MakeSuggestion, player, suspect_id="bento", weapon_id="cordao")
        _finish_refutation(game)
        game.run(c.EndTurn, player)
        while game.active != player:
            game.run(c.EndTurn, game.active)
        # Stay is not available (not transported) and the lock prevents suggesting here.
        game.state.turn.state = TurnState.NO_COMODO  # type: ignore[union-attr]
        reason = game.engine.affordances(game.state, player).reasons.get("suggest", "")
        assert "anterior" in reason


class TestRefutation:
    def test_first_holder_in_seat_order_refutes_and_only_suggester_sees_card(self) -> None:
        game = started(4)
        suggester = game.active
        order = game.state.turn_order
        second, third = order[1], order[2]
        # Ensure: second holds nothing cited, third holds two cited cards.
        cited = ("bento", "cordao", "salao")
        for card in cited:
            game.give_card(third, card) if card not in game.envelope() else None
        for card in cited:
            if card in game.state.hand(second):
                game.give_card(order[3], card)
        game.place_pawn(suggester, tile(11, 10))
        roll(game, (1, 1))
        game.run(c.MoveTo, suggester, path=(room_pos("salao"),))
        events = game.run(c.MakeSuggestion, suggester, suspect_id="bento", weapon_id="cordao")
        types = game.types(events)
        assert types.count("PlayerCouldNotRefute") == 1
        request = next(e for e in events if isinstance(e, ev.RefutationRequested))
        assert request.refuter_id == third
        options = next(e for e in events if isinstance(e, ev.RefutationOptions))
        assert options.audience() == frozenset({third})

        expect_error(ErrorCode.REFUTATION_PENDING, game.run, c.EndTurn, suggester)
        expect_error(ErrorCode.NOT_REFUTER, game.run, c.ShowCard, second, card_id="bento")
        expect_error(ErrorCode.INVALID_CARD, game.run, c.ShowCard, third, card_id="biblioteca")

        shown = game.run(c.ShowCard, third, card_id=options.options[0])
        revealed = next(e for e in shown if isinstance(e, ev.CardRevealed))
        assert revealed.audience() == frozenset({third, suggester})
        assert game.state.turn is not None
        assert game.state.turn.state is TurnState.POS_PALPITE

    def test_unrefuted_when_nobody_holds_cards(self) -> None:
        game = started(3)
        suggester = game.active
        envelope = game.envelope()
        suspect = next(
            card
            for card in envelope
            if card in ("celeste", "otavio", "henrique", "odette", "iris", "bento")
        )
        weapon = next(
            card
            for card in envelope
            if card in ("abridor", "arsenico", "revolver", "cordao", "estatueta", "bengala")
        )
        room = next(card for card in envelope if card not in (suspect, weapon))
        game.place_in_room(suggester, room)
        game.state.turn.state = TurnState.NO_COMODO  # type: ignore[union-attr]
        events = game.run(c.MakeSuggestion, suggester, suspect_id=suspect, weapon_id=weapon)
        types = game.types(events)
        assert types.count("PlayerCouldNotRefute") == 2
        assert "SuggestionUnrefuted" in types

    def test_auto_refute_single(self) -> None:
        game = started(3, auto_refute_single=True)
        suggester = game.active
        refuter = game.state.turn_order[1]
        card = game.state.hand(refuter)[0]
        game.place_in_room(suggester, "salao")
        game.state.turn.state = TurnState.NO_COMODO  # type: ignore[union-attr]
        # Cite exactly one card of refuter: use envelope cards for the others when possible.
        suspect, weapon = _cite_with(game, card)
        events = game.run(c.MakeSuggestion, suggester, suspect_id=suspect, weapon_id=weapon)
        if sum(1 for x in (suspect, weapon, "salao") if x in game.state.hand(refuter)) == 1:
            assert "CardShown" in game.types(events)

    def test_eliminated_player_still_refutes(self) -> None:
        game = started(3)
        first = game.active
        game.run(c.OpenAccusation, first)
        wrong = _wrong_accusation(game)
        game.run(c.ConfirmAccusation, first, **wrong)
        assert game.state.status(first).state is PlayerState.ELIMINADO
        suggester = game.active
        card = game.state.hand(first)[0]
        game.place_in_room(suggester, "salao")
        game.state.turn.state = TurnState.NO_COMODO  # type: ignore[union-attr]
        suspect, weapon = _cite_with(game, card)
        events = game.run(c.MakeSuggestion, suggester, suspect_id=suspect, weapon_id=weapon)
        refuters = [e.refuter_id for e in events if isinstance(e, ev.RefutationRequested)]
        refuters += [e.refuter_id for e in events if isinstance(e, ev.CardRevealed)]
        assert refuters


class TestAccusation:
    def test_correct_accusation_wins(self) -> None:
        game = started(3)
        player = game.active
        s, w, r = _solution(game)
        game.run(c.OpenAccusation, player)
        events = game.run(c.ConfirmAccusation, player, suspect_id=s, weapon_id=w, room_id=r)
        assert "MatchWon" in game.types(events)
        assert game.state.phase is MatchPhase.FINALIZADA
        assert game.state.status(player).state is PlayerState.VENCEDOR

    def test_wrong_accusation_eliminates_and_reveals_privately(self) -> None:
        game = started(3)
        player = game.active
        game.run(c.OpenAccusation, player)
        events = game.run(c.ConfirmAccusation, player, **_wrong_accusation(game))
        revealed = next(e for e in events if isinstance(e, ev.EnvelopeRevealed))
        assert revealed.audience() == frozenset({player})
        assert game.state.status(player).state is PlayerState.ELIMINADO
        assert game.active != player
        pos = game.state.pawn_pos(game.state.suspect_of(player))
        assert pos.startswith("@")

    def test_failed_accusation_can_be_private(self) -> None:
        game = started(3, public_failed_accusation=False)
        player = game.active
        game.run(c.OpenAccusation, player)
        events = game.run(c.ConfirmAccusation, player, **_wrong_accusation(game))
        made = next(e for e in events if isinstance(e, ev.AccusationMade))
        assert made.audience() == frozenset({player})

    def test_all_eliminated_ends_without_winner(self) -> None:
        game = started(3)
        for _ in range(3):
            player = game.active
            game.run(c.OpenAccusation, player)
            game.run(c.ConfirmAccusation, player, **_wrong_accusation(game))
        assert game.state.phase is MatchPhase.FINALIZADA
        assert game.state.outcome is not None
        assert game.state.outcome.winner_id is None

    def test_last_standing_wins_option(self) -> None:
        game = started(3, last_standing_wins=True)
        for _ in range(2):
            player = game.active
            game.run(c.OpenAccusation, player)
            game.run(c.ConfirmAccusation, player, **_wrong_accusation(game))
        assert game.state.phase is MatchPhase.FINALIZADA
        assert game.state.outcome is not None
        assert game.state.outcome.reason == "last_standing"

    def test_cancel_returns_to_previous_state(self) -> None:
        game = started(3)
        player = game.active
        game.run(c.OpenAccusation, player)
        expect_error(ErrorCode.INVALID_PHASE, game.run, c.RollDice, player)
        game.run(c.CancelAccusation, player)
        assert game.state.turn is not None
        assert game.state.turn.state is TurnState.ESCOLHENDO_MOVIMENTO

    def test_incomplete(self) -> None:
        game = started(3)
        player = game.active
        game.run(c.OpenAccusation, player)
        expect_error(
            ErrorCode.INCOMPLETE,
            game.run,
            c.ConfirmAccusation,
            player,
            suspect_id="x",
            weapon_id="revolver",
            room_id="salao",
        )


class TestTimeouts:
    def test_turn_timeout_passes_turn(self) -> None:
        game = started(3)
        first = game.active
        assert game.state.turn is not None and game.state.turn.deadline is not None
        game.now = game.state.turn.deadline + 1
        events = game.run(c.TimeoutExpired, "__system__")
        assert "TurnTimedOut" in game.types(events)
        assert game.active != first

    def test_nothing_to_time_out(self) -> None:
        game = started(3)
        expect_error(ErrorCode.NOTHING_TO_TIME_OUT, game.run, c.TimeoutExpired, "__system__")

    def test_three_timeouts_mark_away_and_skip(self) -> None:
        game = started(3)
        target = game.active
        for _ in range(9):
            assert game.state.turn is not None and game.state.turn.deadline is not None
            game.now = game.state.turn.deadline + 1
            game.run(c.TimeoutExpired, "__system__")
            if game.state.status(target).state is PlayerState.AUSENTE:
                break
        assert game.state.status(target).state is PlayerState.AUSENTE
        # Play through others' turns: target must be skipped.
        for _ in range(4):
            assert game.active != target
            game.run(c.EndTurn, game.active)
        game.run(c.ReturnFromAway, target)
        assert game.state.status(target).state is PlayerState.ATIVO

    def test_refutation_timeout_shows_random_valid_card(self) -> None:
        game = started(3)
        suggester = game.active
        refuter = game.state.turn_order[1]
        cards = game.state.hand(refuter)
        suspect = next((x for x in cards if x in _suspects()), "bento")
        weapon = next((x for x in cards if x in _weapons()), "cordao")
        game.place_in_room(suggester, "salao")
        game.state.turn.state = TurnState.NO_COMODO  # type: ignore[union-attr]
        game.run(c.MakeSuggestion, suggester, suspect_id=suspect, weapon_id=weapon)
        refutation = game.state.refutation
        assert refutation is not None
        game.now = refutation.deadline + 1
        events = game.run(c.TimeoutExpired, "__system__")
        revealed = next(e for e in events if isinstance(e, ev.CardRevealed))
        assert revealed.card_id in refutation.options
        assert game.state.turn is not None
        assert game.state.turn.state is TurnState.POS_PALPITE

    def test_accusation_timeout_cancels(self) -> None:
        game = started(3)
        player = game.active
        game.run(c.OpenAccusation, player)
        assert game.state.turn is not None and game.state.turn.accusation_deadline is not None
        game.now = game.state.turn.accusation_deadline + 1
        events = game.run(c.TimeoutExpired, "__system__")
        assert "AccusationCancelled" in game.types(events)
        assert game.active == player

    def test_lobby_timeout_closes(self) -> None:
        from .helpers import lobby

        game = lobby(2)
        game.now = 16 * 60
        game.run(c.TimeoutExpired, "__system__")
        assert game.state.phase is MatchPhase.ENCERRADA


# -- helpers -------------------------------------------------------------------
def _suspects() -> tuple[str, ...]:
    from solar_varela.domain.catalog import SUSPECT_IDS

    return SUSPECT_IDS


def _weapons() -> tuple[str, ...]:
    from solar_varela.domain.catalog import WEAPON_IDS

    return WEAPON_IDS


def _position() -> type:
    from solar_varela.domain.components import Position

    return Position


def _solution(game: Game) -> tuple[str, str, str]:
    from solar_varela.domain.systems.accusation import envelope

    return envelope(game.state)


def _wrong_accusation(game: Game) -> dict[str, str]:
    s, w, r = _solution(game)
    other_room = "salao" if r != "salao" else "adega"
    return {"suspect_id": s, "weapon_id": w, "room_id": other_room}


def _cite_with(game: Game, card: str) -> tuple[str, str]:
    s, w, _ = _solution(game)
    if card in _suspects():
        return card, w
    if card in _weapons():
        return s, card
    return s, w


def _finish_refutation(game: Game) -> None:
    refutation = game.state.refutation
    if refutation is not None:
        game.run(c.ShowCard, refutation.refuter_id, card_id=refutation.options[0])
