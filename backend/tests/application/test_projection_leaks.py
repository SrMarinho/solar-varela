"""Leak tests (GDD 9.3): no PlayerView carries another player's private information."""

from __future__ import annotations

import random

import pytest

from solar_varela.application.projection.projector import Projector
from solar_varela.domain.components import CardPlace
from solar_varela.domain.state import MatchPhase
from solar_varela.domain.systems.accusation import envelope
from tests.domain.helpers import started
from tests.domain.test_properties import legal_step

PRIVATE_TYPES = {"HandDealt", "RefutationOptions", "CardRevealed", "EnvelopeRevealed"}


@pytest.mark.parametrize("seed", range(12))
def test_views_never_leak(seed: int) -> None:
    game = started(3 + seed % 4, seed=seed)
    rng = random.Random(seed)
    projector = Projector(game.engine)
    for _ in range(120):
        if game.state.phase is not MatchPhase.EM_ANDAMENTO:
            break
        legal_step(game, rng)
        check_all_views(game, projector)


def check_all_views(game, projector: Projector) -> None:  # type: ignore[no-untyped-def]
    state = game.state
    solution = set(envelope(state))
    for viewer in state.turn_order:
        view = projector.view(state, viewer, "ABCDEF", game.now, {})
        own_hand = set(state.hand(viewer))

        assert set(view.me.hand) == own_hand
        assert not set(view.public_cards) & solution
        assert "hand" not in view.players[0].model_dump()

        eliminated_or_over = state.phase is MatchPhase.FINALIZADA or (
            state.status(viewer).state.value == "eliminado"
        )
        if view.me.envelope is not None:
            assert eliminated_or_over
        if view.outcome is not None and view.outcome.envelope is not None:
            assert state.phase is MatchPhase.FINALIZADA

        must_show = view.affordances.must_show_card
        if must_show is not None:
            assert state.refutation is not None
            assert state.refutation.refuter_id == viewer
            assert set(must_show.options) <= own_hand
        if view.refutation is not None:
            assert "options" not in view.refutation.model_dump()

        for card in view.me.seen_cards:
            assert card.card_id in state.hand(card.from_player_id)

        for event in projector.events(state, game.log, viewer):
            if event.type == "EnvelopeSealed":
                pytest.fail("envelope event must never be projected")
            if event.type in PRIVATE_TYPES:
                involved = {
                    v for k, v in event.data.items() if k.endswith("player_id") or k.endswith("_id")
                }
                assert viewer in involved, f"{event.type} leaked to {viewer}"
            if event.type == "HandDealt":
                assert event.data["player_id"] == viewer
                assert set(event.data["cards"]) <= own_hand | set(state.cards_at(CardPlace.HAND))
