"""Abilities of the "Habilidades" mode, phase 2: the rest of investigação and movimento."""

from __future__ import annotations

from solar_varela.domain import commands as c
from solar_varela.domain import events as ev
from solar_varela.domain.abilities import armed
from solar_varela.domain.abilities.effects import playable_ids
from solar_varela.domain.board import room_pos, tile
from solar_varela.domain.catalog import ROOM_IDS, SUSPECT_IDS, WEAPON_IDS
from solar_varela.domain.errors import ErrorCode
from solar_varela.domain.state import TurnState

from .helpers import Game
from .test_abilities import expect_error, give, match, others, roll, use


def seat_after(game: Game, player: str, offset: int = 1) -> str:
    order = game.state.turn_order
    return order[(order.index(player) + offset) % len(order)]


def free(game: Game, ids: tuple[str, ...]) -> str:
    """A card of ``ids`` that is not in the envelope (so a player can hold it)."""
    envelope = set(game.envelope())
    return next(i for i in ids if i not in envelope)


def suggest(game: Game, holders: dict[str, str] | None = None) -> list[ev.Event]:
    """The active player suggests a trio of non-envelope cards; ``holders`` maps each
    cited card to whoever should hold it. Shows a card if asked."""
    player = game.active
    trio = (free(game, SUSPECT_IDS), free(game, WEAPON_IDS), free(game, ROOM_IDS))
    for card, holder in (holders or {}).items():
        game.give_card(holder, trio[("suspect", "weapon", "room").index(card)])
    game.place_in_room(player, trio[2])
    assert game.state.turn is not None
    game.state.turn.state = TurnState.NO_COMODO
    events = game.run(c.MakeSuggestion, player, suspect_id=trio[0], weapon_id=trio[1])
    refutation = game.state.refutation
    if refutation is not None:
        events += game.run(c.ShowCard, refutation.refuter_id, card_id=refutation.options[0])
    return events


def as_active(game: Game, player: str, ability: str, **target: object) -> list[ev.Event]:
    """Lets ``player`` use ``ability`` as if it were their turn, then hands the turn back."""
    previous = game.active
    game.set_active(player)
    give(game, player, ability)
    events = use(game, player, ability, **target)
    game.set_active(previous)
    return events


def disclosed(events: list[ev.Event], to: str) -> list[ev.CardDisclosed]:
    return [e for e in events if isinstance(e, ev.CardDisclosed) and e.player_id == to]


class TestQuestions:
    def test_boato_says_whether_anyone_else_holds_a_card(self) -> None:
        game = match()
        player = game.active
        give(game, player, "boato")
        held = game.state.hand(others(game)[0])[0]
        events = use(game, player, "boato", card_id=held)
        answer = next(e for e in events if isinstance(e, ev.QueryAnswered))
        assert answer.answer is True and answer.about_player_id == ""

    def test_boato_on_an_envelope_card_says_no(self) -> None:
        game = match()
        player = game.active
        give(game, player, "boato")
        events = use(game, player, "boato", card_id=game.envelope()[0])
        assert next(e for e in events if isinstance(e, ev.QueryAnswered)).answer is False

    def test_boato_rejects_own_card(self) -> None:
        game = match()
        player = game.active
        give(game, player, "boato")
        own = game.state.hand(player)[0]
        expect_error(ErrorCode.INVALID_TARGET, use, game, player, "boato", card_id=own)

    def test_locate_names_the_holder_or_the_envelope(self) -> None:
        game = match()
        player = game.active
        give(game, player, "retrato")
        suspect = next(s for s in SUSPECT_IDS if s in game.envelope())
        events = use(game, player, "retrato", suspect_id=suspect)
        located = next(e for e in events if isinstance(e, ev.CardLocated))
        assert located.holder_id == "" and located.card_id == suspect
        assert located.audience() == frozenset({player})

    def test_planta_names_who_holds_a_room(self) -> None:
        game = match()
        player, holder = game.active, others(game)[0]
        room = free(game, ROOM_IDS)
        game.give_card(holder, room)
        give(game, player, "planta")
        events = use(game, player, "planta", room_id=room)
        assert next(e for e in events if isinstance(e, ev.CardLocated)).holder_id == holder


class TestCardsShown:
    def test_diario_shows_an_unseen_card_with_its_holder_once(self) -> None:
        game = match()
        player = game.active
        give(game, player, "diario")
        events = use(game, player, "diario")
        shown = disclosed(events, player)[0]
        assert shown.card_id in game.state.hand(shown.from_player_id)
        expect_error(ErrorCode.ABILITY_SPENT, use, game, player, "diario")

    def test_testemunho_shows_an_unseen_card_of_a_random_player(self) -> None:
        game = match()
        player = game.active
        give(game, player, "testemunho")
        shown = disclosed(use(game, player, "testemunho"), player)[0]
        assert shown.from_player_id != player
        assert shown.card_id in game.state.hand(shown.from_player_id)

    def test_fofoca_repeats_the_last_card_shown_to_a_player(self) -> None:
        game = match(players=4)
        suggester = game.active
        spy = seat_after(game, suggester, 2)
        game.set_active(spy)
        give(game, spy, "fofoca")
        expect_error(ErrorCode.INVALID_TARGET, use, game, spy, "fofoca", player_id=suggester)
        game.set_active(suggester)
        revealed = next(
            e
            for e in suggest(game, {"suspect": seat_after(game, suggester)})
            if isinstance(e, ev.CardRevealed)
        )
        shown = disclosed(as_active(game, spy, "fofoca", player_id=suggester), spy)[0]
        assert (shown.card_id, shown.from_player_id) == (revealed.card_id, revealed.refuter_id)


class TestWatchingSuggestions:
    def test_olhar_atento_sees_the_next_card_shown(self) -> None:
        game = match(players=4)
        suggester = game.active
        watcher = seat_after(game, suggester, 3)
        as_active(game, watcher, "olhar_atento")
        events = suggest(game, {"suspect": seat_after(game, suggester)})
        revealed = next(e for e in events if isinstance(e, ev.CardRevealed))
        assert disclosed(events, watcher)[0].card_id == revealed.card_id
        assert armed.active(game.state, watcher, armed.WATCH) is None

    def test_grampo_sees_cards_shown_by_the_tapped_player(self) -> None:
        game = match(players=4)
        suggester = game.active
        refuter = seat_after(game, suggester)
        listener = seat_after(game, suggester, 2)
        as_active(game, listener, "grampo", player_id=refuter)
        events = suggest(game, {"suspect": refuter, "weapon": refuter, "room": refuter})
        assert disclosed(events, listener)[0].from_player_id == refuter

    def test_contraprova_shows_a_card_of_the_next_possible_refuter(self) -> None:
        game = match(players=4)
        suggester = game.active
        first, second = seat_after(game, suggester), seat_after(game, suggester, 2)
        give(game, suggester, "contraprova")
        use(game, suggester, "contraprova")
        events = suggest(game, {"suspect": first, "weapon": second, "room": second})
        extra = disclosed(events, suggester)
        assert len(extra) == 1 and extra[0].from_player_id == second

    def test_leitura_labial_lists_everyone_who_could_refute(self) -> None:
        game = match(players=4)
        suggester = game.active
        first, third = seat_after(game, suggester), seat_after(game, suggester, 3)
        give(game, suggester, "leitura_labial")
        use(game, suggester, "leitura_labial")
        events = suggest(game, {"suspect": first, "weapon": third, "room": third})
        known = next(e for e in events if isinstance(e, ev.RefutersKnown))
        assert known.refuter_ids == (first, third)
        assert known.audience() == frozenset({suggester})


class TestMovement:
    def test_dado_viciado_sets_a_die(self) -> None:
        game = match()
        player = game.active
        give(game, player, "dado_viciado")
        roll(game, (2, 3))
        use(game, player, "dado_viciado", value=6)
        assert game.state.turn is not None and game.state.turn.dice == (6, 3)

    def test_corrida_rolls_three_dice(self) -> None:
        game = match()
        player = game.active
        give(game, player, "corrida")
        use(game, player, "corrida")
        turn = game.state.turn
        assert turn is not None and turn.state is TurnState.MOVENDO and 1 <= turn.bonus <= 6

    def test_chave_mestra_carries_the_pawn_but_bars_the_suggestion(self) -> None:
        game = match()
        player = game.active
        give(game, player, "chave_mestra")
        use(game, player, "chave_mestra", room_id="galeria")
        assert game.state.pawn_pos(game.state.suspect_of(player)) == room_pos("galeria")
        expect_error(
            ErrorCode.ALREADY_SUGGESTED,
            game.run,
            c.MakeSuggestion,
            player,
            suspect_id=SUSPECT_IDS[0],
            weapon_id=WEAPON_IDS[0],
        )

    def test_carona_goes_to_the_targets_room(self) -> None:
        game = match()
        player, other = game.active, others(game)[0]
        give(game, player, "carona")
        expect_error(ErrorCode.INVALID_TARGET, use, game, player, "carona", player_id=other)
        game.place_in_room(other, "adega")
        use(game, player, "carona", player_id=other)
        assert game.state.pawn_pos(game.state.suspect_of(player)) == room_pos("adega")
        assert game.engine.affordances(game.state, player).can_suggest

    def test_convocacao_brings_a_pawn_to_your_room(self) -> None:
        game = match()
        player, other = game.active, others(game)[0]
        give(game, player, "convocacao")
        game.place_in_room(player, "estufa")
        use(game, player, "convocacao", suspect_id=game.state.suspect_of(other))
        assert game.state.pawn_pos(game.state.suspect_of(other)) == room_pos("estufa")

    def test_porta_trancada_keeps_others_out_walking(self) -> None:
        game = match()
        locker, walker = game.active, others(game)[0]
        give(game, locker, "porta_trancada")
        use(game, locker, "porta_trancada", room_id="cozinha")
        game.set_active(walker)
        game.place_pawn(walker, tile(3, 10))
        roll(game, (1, 1))
        assert room_pos("cozinha") not in game.engine.affordances(game.state, walker).reachable
        expect_error(ErrorCode.BLOCKED, game.run, c.MoveTo, walker, path=(room_pos("cozinha"),))

    def test_atalho_secreto_links_any_two_passage_rooms(self) -> None:
        game = match()
        player = game.active
        give(game, player, "atalho_secreto")
        expect_error(ErrorCode.ABILITY_UNAVAILABLE, use, game, player, "atalho_secreto")
        game.place_in_room(player, "cozinha")
        expect_error(
            ErrorCode.INVALID_TARGET, use, game, player, "atalho_secreto", room_id="galeria"
        )
        use(game, player, "atalho_secreto", room_id="observatorio")
        assert game.state.pawn_pos(game.state.suspect_of(player)) == room_pos("observatorio")


def test_every_phase_two_ability_is_playable() -> None:
    ids = [
        "boato",
        "olhar_atento",
        "grampo",
        "diario",
        "contraprova",
        "leitura_labial",
        "retrato",
        "laudo",
        "planta",
        "testemunho",
        "fofoca",
        "dado_viciado",
        "chave_mestra",
        "carona",
        "convocacao",
        "porta_trancada",
        "corrida",
        "atalho_secreto",
    ]
    assert set(ids) <= set(playable_ids())
