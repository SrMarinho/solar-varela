"""Property tests: random legal play keeps invariants and replays exactly (GDD 9.3)."""

from __future__ import annotations

import random

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from solar_varela.domain import commands as c
from solar_varela.domain.abilities.catalog import ABILITIES_BY_ID, TargetKind
from solar_varela.domain.abilities.rules import AbilityRules
from solar_varela.domain.catalog import ALL_CARD_IDS, ROOM_IDS, SUSPECT_IDS, WEAPON_IDS
from solar_varela.domain.errors import DomainError
from solar_varela.domain.state import MatchPhase, MatchState

from .helpers import Game, started


def random_target(game: Game, player: str, ability_id: str, rng: random.Random) -> c.AbilityTarget:
    kind = ABILITIES_BY_ID[ability_id].target
    others = [p for p in game.state.turn_order if p != player]
    return c.AbilityTarget(
        player_id=rng.choice(others)
        if kind in (TargetKind.PLAYER, TargetKind.PLAYER_CARD)
        else None,
        card_id=rng.choice(ALL_CARD_IDS),
        suspect_id=rng.choice(SUSPECT_IDS),
        weapon_id=rng.choice(WEAPON_IDS),
        room_id=rng.choice(ROOM_IDS),
        value=rng.randint(1, 6),
    )


def ability_options(
    game: Game, player: str, rng: random.Random
) -> list[tuple[type[c.Command], dict[str, object]]]:
    a = game.engine.affordances(game.state, player)
    options: list[tuple[type[c.Command], dict[str, object]]] = []
    if a.ability_offer:
        options.append((c.ChooseAbility, {"ability_id": rng.choice(a.ability_offer)}))
    for option in a.abilities:
        if not option.usable:
            continue
        target = random_target(game, player, option.ability_id, rng)
        if AbilityRules().target_error(game.state, player, option.ability_id, target) is None:
            options.append((c.UseAbility, {"ability_id": option.ability_id, "target": target}))
    return options


def legal_step(game: Game, rng: random.Random) -> None:
    state = game.state
    if state.refutation is not None:
        refutation = state.refutation
        if rng.random() < 0.2:
            game.now = refutation.deadline + 1
            game.run(c.TimeoutExpired, "__system__")
        else:
            game.run(c.ShowCard, refutation.refuter_id, card_id=rng.choice(refutation.options))
        return
    player = game.active
    a = game.engine.affordances(state, player)
    options: list[tuple[type[c.Command], dict[str, object]]] = []
    if a.can_roll:
        options.append((c.RollDice, {}))
    if a.can_use_passage:
        options.append((c.UseSecretPassage, {}))
    if a.can_stay:
        options.append((c.StayInRoom, {}))
    if a.reachable:
        options.append((c.MoveTo, {"path": rng.choice(list(a.reachable.values()))}))
    if a.can_suggest:
        options.append(
            (
                c.MakeSuggestion,
                {"suspect_id": rng.choice(SUSPECT_IDS), "weapon_id": rng.choice(WEAPON_IDS)},
            )
        )
    if a.can_accuse and rng.random() < 0.05:
        options.append((c.OpenAccusation, {}))
    if a.can_confirm_accusation:
        options.append(
            (
                c.ConfirmAccusation,
                {
                    "suspect_id": rng.choice(SUSPECT_IDS),
                    "weapon_id": rng.choice(WEAPON_IDS),
                    "room_id": rng.choice(ROOM_IDS),
                },
            )
        )
        options.append((c.CancelAccusation, {}))
    if a.can_end_turn:
        options.append((c.EndTurn, {}))
    options.extend(ability_options(game, player, rng))
    if not options or rng.random() < 0.05:
        deadline = game.engine.next_deadline(state)
        assert deadline is not None
        game.now = deadline + 1
        game.run(c.TimeoutExpired, "__system__")
        return
    command, kwargs = rng.choice(options)
    game.run(command, player, **kwargs)


@settings(max_examples=60, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(
    players=st.integers(min_value=3, max_value=6),
    seed=st.integers(0, 10_000),
    mode=st.sampled_from(["classico", "habilidades"]),
)
def test_random_play_keeps_invariants_and_replays(players: int, seed: int, mode: str) -> None:
    game = started(players, seed=seed, mode=mode)
    rng = random.Random(seed)
    for _ in range(250):
        if game.state.phase is not MatchPhase.EM_ANDAMENTO:
            break
        try:
            legal_step(game, rng)
        except DomainError as error:  # pragma: no cover - would be a bug
            raise AssertionError(f"affordance offered an illegal action: {error}") from error

    initial = MatchState(match_id="m1", seed=seed, created_at=0.0)
    replayed = game.engine.replay(initial, [r.event for r in game.log])
    assert replayed.to_dict() == game.state.to_dict()
    versions = [r.version for r in game.log]
    assert versions == list(range(1, len(versions) + 1))
