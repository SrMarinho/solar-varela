from __future__ import annotations

import pytest

from solar_varela.domain import commands as c
from solar_varela.domain import events as ev
from solar_varela.domain.abilities import armed, dealer
from solar_varela.domain.abilities.catalog import ABILITIES_BY_ID, MAX_ABILITIES
from solar_varela.domain.board import tile
from solar_varela.domain.catalog import CardKind, card_kind
from solar_varela.domain.components import AbilityHand, AbilityOffer, Intuition, PlayerState
from solar_varela.domain.errors import DomainError, ErrorCode
from solar_varela.domain.state import MatchState, TurnState

from .helpers import Game, started

T = c.AbilityTarget


def expect_error(code: ErrorCode, fn, *args, **kwargs) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(DomainError) as info:
        fn(*args, **kwargs)
    assert info.value.code is code


def match(players: int = 3, seed: int = 7) -> Game:
    return started(players, seed, mode="habilidades")


def give(game: Game, player: str, *abilities: str, points: int = 6) -> None:
    """Test-only surgery: hand ``player`` these abilities, ready, with ``points``."""
    entity = game.state.player_entity(player)
    game.state.world.remove(entity, AbilityOffer)
    game.state.world.get(entity, AbilityHand).slots = tuple(
        (a, 0, -1 if ABILITIES_BY_ID[a].uses is None else ABILITIES_BY_ID[a].uses)
        for a in abilities
    )
    game.state.world.get(entity, Intuition).points = points


def use(game: Game, player: str, ability: str, **target: object) -> list[ev.Event]:
    return game.run(c.UseAbility, player, ability_id=ability, target=T(**target))  # type: ignore[arg-type]


def roll(game: Game, dice: tuple[int, int]) -> None:
    game.run(c.RollDice, game.active)
    assert game.state.turn is not None
    game.state.turn.dice = dice


def others(game: Game) -> list[str]:
    return [p for p in game.state.turn_order if p != game.active]


def points(game: Game, player: str) -> int:
    held = armed.intuition(game.state, player)
    assert held is not None
    return held.points


class TestMode:
    def test_classic_has_no_abilities(self) -> None:
        game = started()
        assert armed.hand(game.state, game.active) is None
        expect_error(ErrorCode.MODE_DISABLED, use, game, game.active, "lupa")

    def test_unknown_mode_is_rejected(self) -> None:
        with pytest.raises(DomainError) as info:
            started(mode="xadrez")
        assert info.value.code is ErrorCode.INVALID_SETTINGS

    def test_every_player_is_offered_three_distinct_abilities(self) -> None:
        game = match()
        offers = [e for e in (r.event for r in game.log) if isinstance(e, ev.AbilitiesOffered)]
        assert [o.player_id for o in offers] == list(game.state.turn_order)
        seen = [a for o in offers for a in o.options]
        assert all(len(o.options) == 3 for o in offers)
        assert len(seen) == len(set(seen))
        assert all(o.audience() == frozenset({o.player_id}) for o in offers)

    @pytest.mark.parametrize("seed", range(30))
    def test_intuition_economy_is_never_in_the_opening_offer(self, seed: int) -> None:
        game = match(6, seed)
        offers = [e for e in (r.event for r in game.log) if isinstance(e, ev.AbilitiesOffered)]
        assert not any(ABILITIES_BY_ID[a].needs_spender for o in offers for a in o.options)

    def test_economy_is_only_drawn_with_something_to_spend_on(self) -> None:
        game = match()
        player = game.active
        give(game, player, "heranca")
        assert not any(
            ABILITIES_BY_ID[a].needs_spender for a in dealer.pool(game.state, player, ("heranca",))
        )
        give(game, player, "heranca", "lupa")
        assert {"cafe", "meditacao"} <= set(dealer.pool(game.state, player, ("heranca",)))

    def test_choose_one_of_the_offer(self) -> None:
        game = match()
        player = game.state.turn_order[1]
        options = armed.offer(game.state, player).options  # type: ignore[union-attr]
        expect_error(ErrorCode.INVALID_TARGET, game.run, c.ChooseAbility, player, ability_id="x")
        game.run(c.ChooseAbility, player, ability_id=options[1])
        assert armed.hand(game.state, player).slots[0][0] == options[1]  # type: ignore[union-attr]
        expect_error(ErrorCode.NO_OFFER, game.run, c.ChooseAbility, player, ability_id=options[0])

    def test_ending_a_turn_without_choosing_picks_one(self) -> None:
        game = match()
        player = game.active
        options = armed.offer(game.state, player).options  # type: ignore[union-attr]
        events = game.run(c.EndTurn, player)
        chosen = next(e for e in events if isinstance(e, ev.AbilityChosen))
        assert chosen.automatic and chosen.ability_id in options
        assert armed.offer(game.state, player) is None


class TestIntuition:
    def test_gains_one_per_own_turn_up_to_the_cap(self) -> None:
        game = match()
        first = game.active
        assert points(game, first) == 2  # 1 to start, +1 for the first turn
        for _ in range(3 * 8):
            game.run(c.EndTurn, game.active)
        held = armed.intuition(game.state, first)
        assert held is not None and held.points == held.cap

    def test_paying_cost_and_cooldown(self) -> None:
        game = match()
        player, target = game.active, others(game)[0]
        give(game, player, "dossie", points=5)
        use(game, player, "dossie", player_id=target)
        assert points(game, player) == 3
        expect_error(ErrorCode.ABILITY_COOLDOWN, use, game, player, "dossie", player_id=target)

    def test_not_enough_intuition(self) -> None:
        game = match()
        player = game.active
        give(game, player, "lupa", points=2)
        expect_error(
            ErrorCode.NOT_ENOUGH_INTUITION, use, game, player, "lupa", player_id=others(game)[0]
        )

    def test_only_on_your_turn_and_only_held(self) -> None:
        game = match()
        other = others(game)[0]
        give(game, other, "dossie")
        expect_error(ErrorCode.NOT_YOUR_TURN, use, game, other, "dossie", player_id=game.active)
        give(game, game.active, "dossie")
        expect_error(ErrorCode.ABILITY_NOT_HELD, use, game, game.active, "lupa")

    def test_target_must_be_another_player(self) -> None:
        game = match()
        give(game, game.active, "dossie")
        expect_error(ErrorCode.INVALID_TARGET, use, game, game.active, "dossie")
        expect_error(
            ErrorCode.INVALID_TARGET, use, game, game.active, "dossie", player_id=game.active
        )


class TestInvestigation:
    def test_lupa_shows_a_card_of_the_target_only_to_the_user(self) -> None:
        game = match()
        player, target = game.active, others(game)[0]
        give(game, player, "lupa")
        events = use(game, player, "lupa", player_id=target)
        used = next(e for e in events if isinstance(e, ev.AbilityUsed))
        shown = next(e for e in events if isinstance(e, ev.CardDisclosed))
        assert used.audience() is None and used.target_player_id == target
        assert shown.audience() == frozenset({player})
        assert shown.card_id in game.state.hand(target)

    def test_interrogatorio_answers_yes_or_no(self) -> None:
        game = match()
        player, target = game.active, others(game)[0]
        give(game, player, "interrogatorio")
        card = game.state.hand(target)[0]
        events = use(game, player, "interrogatorio", player_id=target, card_id=card)
        answer = next(e for e in events if isinstance(e, ev.QueryAnswered))
        assert answer.answer is True and answer.audience() == frozenset({player})

    def test_dossie_counts_by_kind(self) -> None:
        game = match()
        player, target = game.active, others(game)[0]
        give(game, player, "dossie")
        profile = next(
            e
            for e in use(game, player, "dossie", player_id=target)
            if isinstance(e, ev.HandProfiled)
        )
        kinds = [card_kind(card) for card in game.state.hand(target)]
        assert (profile.suspects, profile.weapons, profile.rooms) == (
            kinds.count(CardKind.SUSPECT),
            kinds.count(CardKind.WEAPON),
            kinds.count(CardKind.ROOM),
        )

    def test_teoria_scores_the_hypothesis_once(self) -> None:
        game = match()
        player = game.active
        give(game, player, "teoria")
        s, w, r = sorted(game.envelope(), key=lambda x: list(CardKind).index(card_kind(x)))
        events = use(game, player, "teoria", suspect_id=s, weapon_id=w, room_id=r)
        assert next(e for e in events if isinstance(e, ev.TheoryScored)).hits == 3
        game.state.world.get(game.state.player_entity(player), Intuition).points = 6
        expect_error(
            ErrorCode.ABILITY_SPENT,
            use,
            game,
            player,
            "teoria",
            suspect_id=s,
            weapon_id=w,
            room_id=r,
        )


class TestMovement:
    def test_atalho_adds_two_after_rolling(self) -> None:
        game = match()
        player = game.active
        give(game, player, "atalho")
        expect_error(ErrorCode.ABILITY_UNAVAILABLE, use, game, player, "atalho")
        roll(game, (1, 1))
        use(game, player, "atalho")
        assert game.state.turn is not None and game.state.turn.bonus == 2
        game.place_pawn(player, tile(8, 3))
        game.run(c.MoveTo, player, path=(tile(8, 4), tile(8, 5), tile(8, 6), tile(8, 7)))

    def test_segundo_folego_rerolls(self) -> None:
        game = match()
        player = game.active
        give(game, player, "segundo_folego")
        roll(game, (1, 1))
        events = use(game, player, "segundo_folego")
        assert any(isinstance(e, ev.DiceRolled) for e in events)

    def test_passos_leves_walks_through_pawns(self) -> None:
        game = match()
        player, other = game.active, others(game)[0]
        give(game, player, "passos_leves")
        game.place_pawn(player, tile(8, 5))
        game.place_pawn(other, tile(8, 6))
        use(game, player, "passos_leves")
        roll(game, (1, 1))
        game.run(c.MoveTo, player, path=(tile(8, 6), tile(8, 7)))

    def test_passos_leves_cannot_stop_on_a_pawn(self) -> None:
        game = match()
        player, other = game.active, others(game)[0]
        give(game, player, "passos_leves")
        game.place_pawn(player, tile(8, 5))
        game.place_pawn(other, tile(8, 6))
        use(game, player, "passos_leves")
        roll(game, (1, 0))
        assert tile(8, 6) not in game.engine.affordances(game.state, player).reachable
        expect_error(ErrorCode.BLOCKED, game.run, c.MoveTo, player, path=(tile(8, 6),))


class TestSuggestion:
    def _suggest_in_cozinha(self, game: Game, player: str, suspect: str) -> list[ev.Event]:
        game.place_in_room(player, "cozinha")
        assert game.state.turn is not None
        game.state.turn.state = TurnState.NO_COMODO
        return game.run(c.MakeSuggestion, player, suspect_id=suspect, weapon_id="abridor")

    def test_pressao_starts_refutation_at_the_target(self) -> None:
        game = match(players=4)
        player = game.active
        last = others(game)[-1]
        give(game, player, "pressao")
        use(game, player, "pressao", player_id=last)
        events = self._suggest_in_cozinha(game, player, "celeste")
        asked = [
            e.player_id if isinstance(e, ev.PlayerCouldNotRefute) else e.refuter_id  # type: ignore[union-attr]
            for e in events
            if isinstance(e, ev.PlayerCouldNotRefute | ev.RefutationRequested | ev.CardRevealed)
        ]
        assert asked[0] == last
        assert armed.active(game.state, player, armed.REFUTE_FIRST) is None

    def test_imunidade_keeps_the_pawn_in_place(self) -> None:
        game = match()
        protected = others(game)[0]
        game.state.turn.active_player_id = protected  # type: ignore[union-attr]
        give(game, protected, "imunidade")
        use(game, protected, "imunidade")
        game.state.turn.active_player_id = others(game)[0]  # type: ignore[union-attr]
        suggester = game.active
        before = game.state.pawn_pos(game.state.suspect_of(protected))
        events = self._suggest_in_cozinha(game, suggester, game.state.suspect_of(protected))
        assert not any(isinstance(e, ev.PawnSummoned) for e in events)
        assert game.state.pawn_pos(game.state.suspect_of(protected)) == before


class TestIntuitionAbilities:
    def test_furto_moves_two_points(self) -> None:
        game = match()
        player, target = game.active, others(game)[0]
        give(game, player, "furto", points=3)
        game.state.world.get(game.state.player_entity(target), Intuition).points = 4
        use(game, player, "furto", player_id=target)
        assert points(game, player) == 2 and points(game, target) == 2

    def test_meditacao_gains_two_and_skips_moving(self) -> None:
        game = match()
        player = game.active
        give(game, player, "meditacao", points=1)
        use(game, player, "meditacao")
        assert points(game, player) == 3
        assert game.state.turn is not None
        assert game.state.turn.state in (TurnState.NO_COMODO, TurnState.NO_CORREDOR)
        expect_error(ErrorCode.INVALID_PHASE, game.run, c.RollDice, player)


class TestAccusation:
    def _wrong(self, game: Game, player: str) -> list[ev.Event]:
        envelope = set(game.envelope())
        trio = next(
            (s, w, r)
            for s in ("celeste", "otavio")
            for w in ("abridor", "arsenico")
            for r in ("cozinha", "salao")
            if {s, w, r} != envelope
        )
        game.run(c.OpenAccusation, player)
        return game.run(
            c.ConfirmAccusation, player, suspect_id=trio[0], weapon_id=trio[1], room_id=trio[2]
        )

    def test_segunda_chance_keeps_the_accuser_in_and_the_envelope_closed(self) -> None:
        game = match()
        player = game.active
        give(game, player, "segunda_chance")
        use(game, player, "segunda_chance")
        events = self._wrong(game, player)
        assert not any(isinstance(e, ev.EnvelopeRevealed | ev.PlayerEliminated) for e in events)
        assert game.state.status(player).state is PlayerState.ATIVO
        assert not game.state.status(player).has_accused

    def test_failed_accusation_deals_one_more_to_active_players(self) -> None:
        game = match(players=4)
        accuser = game.active
        for p in game.state.turn_order:
            give(game, p, "dossie")
        full = others(game)[0]
        give(game, full, "dossie", "lupa", "furto")
        events = self._wrong(game, accuser)
        drawn = {e.player_id for e in events if isinstance(e, ev.AbilityDrawn)}
        assert accuser not in drawn and full not in drawn
        assert drawn == set(others_after(game, accuser)) - {full}
        for p in game.state.turn_order:
            assert len(armed.hand(game.state, p).slots) <= MAX_ABILITIES  # type: ignore[union-attr]


def others_after(game: Game, eliminated: str) -> list[str]:
    return [p for p in game.state.turn_order if p != eliminated]


class TestReplay:
    def test_a_match_with_abilities_replays_exactly(self) -> None:
        game = match()
        for _ in range(6):
            game.run(c.EndTurn, game.active)
        rebuilt = game.engine.replay(
            MatchState(match_id="m1", seed=7, created_at=0.0), [r.event for r in game.log]
        )
        assert rebuilt.to_dict() == game.state.to_dict()
