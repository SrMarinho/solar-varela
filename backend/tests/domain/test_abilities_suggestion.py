"""Abilities of the "Habilidades" mode, phases 3 and 4: suggestion, refutation, sabotage
and Intuição."""

from __future__ import annotations

from solar_varela.domain import commands as c
from solar_varela.domain import events as ev
from solar_varela.domain.abilities import armed
from solar_varela.domain.abilities.appliers import on_turn_started
from solar_varela.domain.abilities.catalog import ABILITIES_BY_ID
from solar_varela.domain.abilities.effects import playable_ids
from solar_varela.domain.board import room_pos
from solar_varela.domain.catalog import ROOM_IDS, SUSPECT_IDS, WEAPON_IDS
from solar_varela.domain.components import AbilityHand, Intuition, Position, TurnFlags
from solar_varela.domain.errors import ErrorCode
from solar_varela.domain.state import TurnState

from .helpers import Game
from .test_abilities import expect_error, give, match, others, points, use
from .test_abilities_investigation import as_active, disclosed, free, seat_after, suggest


def trio(game: Game) -> tuple[str, str, str]:
    """The trio ``suggest`` cites."""
    return free(game, SUSPECT_IDS), free(game, WEAPON_IDS), free(game, ROOM_IDS)


def of(events: list[ev.Event], kind: type[ev.Event]) -> list[ev.Event]:
    return [e for e in events if isinstance(e, kind)]


def revealed(events: list[ev.Event]) -> ev.CardRevealed:
    return next(e for e in events if isinstance(e, ev.CardRevealed))


class TestSuggesting:
    def test_insistencia_lifts_the_repeat_room_lock(self) -> None:
        game = match()
        player = game.active
        give(game, player, "insistencia")
        expect_error(ErrorCode.ABILITY_UNAVAILABLE, use, game, player, "insistencia")
        game.place_in_room(player, "estufa")
        game.state.world.get(
            game.state.player_entity(player), TurnFlags
        ).suggestion_lock_room = "estufa"
        assert game.state.turn is not None
        game.state.turn.state = TurnState.NO_COMODO
        assert not game.engine.affordances(game.state, player).can_suggest
        use(game, player, "insistencia")
        assert game.engine.affordances(game.state, player).can_suggest

    def test_distancia_suggests_without_moving_anything(self) -> None:
        game = match()
        player = game.active
        give(game, player, "distancia")
        suspect, weapon, room = trio(game)
        pawn = game.state.pawn_pos(suspect)
        events = use(game, player, "distancia", suspect_id=suspect, weapon_id=weapon, room_id=room)
        made = next(e for e in events if isinstance(e, ev.SuggestionMade))
        assert made.remote and made.room_id == room
        assert not of(events, ev.PawnSummoned) and not of(events, ev.WeaponMoved)
        assert game.state.pawn_pos(suspect) == pawn
        flags = game.state.world.get(game.state.player_entity(player), TurnFlags)
        assert flags.suggestion_lock_room != room

    def test_segundo_palpite_allows_one_more(self) -> None:
        game = match()
        player = game.active
        give(game, player, "segundo_palpite")
        expect_error(ErrorCode.ABILITY_UNAVAILABLE, use, game, player, "segundo_palpite")
        suggest(game)
        assert game.state.turn is not None and game.state.turn.state is TurnState.POS_PALPITE
        use(game, player, "segundo_palpite")
        assert game.engine.affordances(game.state, player).can_suggest
        events = game.run(c.MakeSuggestion, player, suspect_id=SUSPECT_IDS[0], weapon_id="abridor")
        assert of(events, ev.SuggestionMade)


class TestRefutation:
    def test_testemunha_chave_asks_only_the_chosen_player(self) -> None:
        game = match(players=4)
        suggester = game.active
        first, third = seat_after(game, suggester), seat_after(game, suggester, 3)
        give(game, suggester, "testemunha_chave")
        use(game, suggester, "testemunha_chave", player_id=third)
        events = suggest(game, {"suspect": first, "weapon": third, "room": third})
        assert not of(events, ev.PlayerCouldNotRefute)
        assert revealed(events).refuter_id == third

    def test_escolha_forcada_makes_the_refuter_show_that_card(self) -> None:
        game = match(players=4)
        suggester = game.active
        first = seat_after(game, suggester)
        weapon = trio(game)[1]
        give(game, suggester, "escolha_forcada")
        use(game, suggester, "escolha_forcada", card_id=weapon)
        events = suggest(game, {"suspect": first, "weapon": first, "room": first})
        shown = revealed(events)
        assert (shown.card_id, shown.reason) == (weapon, "forced")

    def test_grupo_makes_everyone_able_show_a_card(self) -> None:
        game = match(players=4)
        suggester = game.active
        seats = [seat_after(game, suggester, n) for n in (1, 2, 3)]
        give(game, suggester, "grupo")
        use(game, suggester, "grupo")
        events = suggest(game, {"suspect": seats[0], "weapon": seats[1], "room": seats[2]})
        assert revealed(events).refuter_id == seats[0]
        assert {e.from_player_id for e in disclosed(events, suggester)} == set(seats[1:])

    def test_alibi_passes_once_without_saying_why(self) -> None:
        game = match(players=4)
        suggester = game.active
        first, second = seat_after(game, suggester), seat_after(game, suggester, 2)
        as_active(game, first, "alibi")
        events = suggest(game, {"suspect": first, "weapon": second, "room": second})
        assert [e.player_id for e in of(events, ev.RefutationSkipped)] == [first]  # type: ignore[attr-defined]
        assert not of(events, ev.PlayerCouldNotRefute)
        assert revealed(events).refuter_id == second
        assert armed.active(game.state, first, armed.ALIBI) is None

    def test_fumaca_hides_the_trio_and_moves_nothing(self) -> None:
        game = match(players=4)
        suggester = game.active
        give(game, suggester, "fumaca")
        use(game, suggester, "fumaca")
        events = suggest(game, {"suspect": seat_after(game, suggester)})
        made = next(e for e in events if isinstance(e, ev.SuggestionMade))
        assert made.hidden and made.audience() == frozenset({suggester})
        assert of(events, ev.SuggestionHidden)
        assert not of(events, ev.PawnSummoned) and not of(events, ev.WeaponMoved)

    def test_plantar_brings_a_weapon_here(self) -> None:
        game = match()
        player = game.active
        give(game, player, "plantar")
        game.place_in_room(player, "galeria")
        weapon = next(
            w
            for w in WEAPON_IDS
            if game.state.world.get(game.state.weapon_entity(w), Position).pos
            != room_pos("galeria")
        )
        use(game, player, "plantar", weapon_id=weapon)
        assert game.state.world.get(game.state.weapon_entity(weapon), Position).pos == room_pos(
            "galeria"
        )


class TestSabotage:
    def test_disfarce_stops_investigation_but_not_furto(self) -> None:
        game = match()
        player, target = game.active, others(game)[0]
        as_active(game, target, "disfarce")
        give(game, player, "lupa", "furto")
        events = use(game, player, "lupa", player_id=target)
        assert of(events, ev.AbilityBlocked) and not disclosed(events, player)
        game.state.world.get(game.state.player_entity(target), Intuition).points = 2
        game.state.world.get(game.state.player_entity(player), Intuition).points = 6
        events = use(game, player, "furto", player_id=target)
        assert not of(events, ev.AbilityBlocked)

    def test_contraespionagem_cancels_the_next_ability_against_you(self) -> None:
        game = match()
        player, target = game.active, others(game)[0]
        as_active(game, target, "contraespionagem")
        give(game, player, "dossie", "lupa")
        blocked = of(use(game, player, "dossie", player_id=target), ev.AbilityBlocked)
        assert blocked and blocked[0].blocker_id == "contraespionagem"  # type: ignore[attr-defined]
        assert not of(use(game, player, "lupa", player_id=target), ev.AbilityBlocked)

    def test_atraso_counts_a_single_die(self) -> None:
        game = match()
        player, target = game.active, others(game)[0]
        give(game, player, "atraso")
        use(game, player, "atraso", player_id=target)
        give(game, player, "atraso")
        expect_error(ErrorCode.INVALID_TARGET, use, game, player, "atraso", player_id=target)
        game.set_active(target)
        game.run(c.RollDice, target)
        turn = game.state.turn
        assert turn is not None and turn.dice is not None and turn.bonus == -turn.dice[1]

    def test_bloqueio_stops_the_targets_abilities(self) -> None:
        game = match()
        player, target = game.active, others(game)[0]
        give(game, player, "bloqueio")
        use(game, player, "bloqueio", player_id=target)
        game.set_active(target)
        give(game, target, "atalho")
        expect_error(ErrorCode.ABILITY_UNAVAILABLE, use, game, target, "atalho")

    def test_trancar_passagens_closes_them_for_the_others(self) -> None:
        game = match()
        locker, other = game.active, others(game)[0]
        give(game, locker, "trancar_passagens")
        use(game, locker, "trancar_passagens")
        game.place_in_room(locker, "cozinha")
        assert game.engine.affordances(game.state, locker).can_use_passage
        game.set_active(other)
        game.place_in_room(other, "cozinha")
        assert not game.engine.affordances(game.state, other).can_use_passage


class TestIntuitionAndTime:
    def test_inspiracao_pays_one_and_cuts_the_other_cooldowns(self) -> None:
        game = match()
        player, target = game.active, others(game)[0]
        give(game, player, "lupa", "inspiracao")
        use(game, player, "lupa", player_id=target)
        before = armed.slot(game.state, player, "lupa")
        spent = points(game, player)
        use(game, player, "inspiracao")
        after = armed.slot(game.state, player, "lupa")
        assert before is not None and after is not None and after[1] == before[1] - 2
        cost = ABILITIES_BY_ID["inspiracao"].cost
        assert points(game, player) == spent - cost + 1

    def test_cronometrista_adds_a_minute(self) -> None:
        game = match()
        player = game.active
        give(game, player, "cronometrista")
        assert game.state.turn is not None
        deadline = game.state.turn.deadline
        assert deadline is not None
        use(game, player, "cronometrista")
        assert game.state.turn.deadline == deadline + 60

    def test_cafe_pays_two_more_next_turn(self) -> None:
        game = match()
        player = game.active
        give(game, player, "cafe", points=3)
        use(game, player, "cafe")
        assert points(game, player) == 1
        on_turn_started(game.state, player)
        assert points(game, player) == 4
        assert armed.active(game.state, player, armed.COFFEE) is None

    def test_concentracao_raises_the_cap_once(self) -> None:
        game = match()
        player = game.active
        give(game, player, "concentracao")
        use(game, player, "concentracao")
        held = armed.intuition(game.state, player)
        assert held is not None and held.cap == 8
        expect_error(ErrorCode.ABILITY_SPENT, use, game, player, "concentracao")

    def test_heranca_draws_one_more(self) -> None:
        game = match()
        player = game.active
        give(game, player, "heranca")
        events = use(game, player, "heranca")
        assert of(events, ev.AbilityDrawn)
        hand = game.state.world.get(game.state.player_entity(player), AbilityHand)
        assert len(hand.slots) == 2

    def test_heranca_respects_the_limit(self) -> None:
        game = match()
        player = game.active
        give(game, player, "heranca", "lupa", "atalho")
        expect_error(ErrorCode.ABILITY_UNAVAILABLE, use, game, player, "heranca")

    def test_troca_swaps_one_ability_for_a_drawn_one(self) -> None:
        game = match()
        player = game.active
        give(game, player, "troca", "lupa")
        drawn = of(use(game, player, "troca", ability_id="lupa"), ev.AbilityDrawn)[0]
        held = {s[0] for s in armed.hand(game.state, player).slots}  # type: ignore[union-attr]
        assert "lupa" not in held and drawn.ability_id in held  # type: ignore[attr-defined]


def test_troca_alone_rerolls_itself() -> None:
    game = match()
    player = game.active
    give(game, player, "troca")
    drawn = of(use(game, player, "troca", ability_id="troca"), ev.AbilityDrawn)[0]
    held = [s[0] for s in armed.hand(game.state, player).slots]  # type: ignore[union-attr]
    assert held == [drawn.ability_id] != ["troca"]  # type: ignore[attr-defined]


def test_all_fifty_abilities_are_playable() -> None:
    assert set(playable_ids()) == set(ABILITIES_BY_ID)
    assert len(ABILITIES_BY_ID) == 50
