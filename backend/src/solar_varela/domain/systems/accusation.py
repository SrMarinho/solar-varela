"""Accusation and end of match (GDD 3.7, 3.8)."""

from __future__ import annotations

from collections.abc import Mapping

from solar_varela.domain import commands as cmd
from solar_varela.domain import events as ev
from solar_varela.domain.abilities import armed, dealer
from solar_varela.domain.board import PATHFINDER, is_room
from solar_varela.domain.catalog import (
    ACCUSATION_TIMER_SECONDS,
    ROOMS_BY_ID,
    SUSPECTS_BY_ID,
    WEAPONS_BY_ID,
    CardKind,
    card_kind,
)
from solar_varela.domain.components import CardPlace
from solar_varela.domain.errors import ErrorCode
from solar_varela.domain.state import MatchState, TurnState
from solar_varela.domain.systems.base import (
    Decision,
    Handler,
    System,
    fail,
    require_active_turn,
    require_turn_state,
)
from solar_varela.domain.systems.turn import TurnSystem

OPEN_ACCUSATION_STATES = (
    TurnState.ESCOLHENDO_MOVIMENTO,
    TurnState.MOVENDO,
    TurnState.NO_COMODO,
    TurnState.NO_CORREDOR,
    TurnState.POS_PALPITE,
)


def envelope(state: MatchState) -> tuple[str, str, str]:
    cards = state.cards_at(CardPlace.ENVELOPE)
    by_kind = {card_kind(c): c for c in cards}
    return by_kind[CardKind.SUSPECT], by_kind[CardKind.WEAPON], by_kind[CardKind.ROOM]


class AccusationSystem(System):
    def __init__(self, turns: TurnSystem) -> None:
        self._turns = turns

    def handlers(self) -> Mapping[type[cmd.Command], Handler]:
        return {
            cmd.OpenAccusation: self._open,
            cmd.CancelAccusation: self._cancel,
            cmd.ConfirmAccusation: self._confirm,
        }

    def _open(self, d: Decision, c: cmd.OpenAccusation) -> None:
        turn = require_active_turn(d.state, c.player_id)
        require_turn_state(turn, *OPEN_ACCUSATION_STATES)
        if d.state.status(c.player_id).has_accused:
            raise fail(ErrorCode.ALREADY_ACCUSED, "Você já fez sua acusação.")
        d.emit(
            ev.AccusationOpened(player_id=c.player_id, deadline=d.now + ACCUSATION_TIMER_SECONDS)
        )

    def _cancel(self, d: Decision, c: cmd.CancelAccusation) -> None:
        turn = require_active_turn(d.state, c.player_id)
        require_turn_state(turn, TurnState.ACUSANDO)
        d.emit(ev.AccusationCancelled(player_id=c.player_id))

    def cancel_by_timeout(self, d: Decision) -> None:
        turn = d.state.turn
        assert turn is not None
        d.emit(ev.AccusationCancelled(player_id=turn.active_player_id, timed_out=True))

    def _confirm(self, d: Decision, c: cmd.ConfirmAccusation) -> None:
        state = d.state
        turn = require_active_turn(state, c.player_id)
        require_turn_state(turn, TurnState.ACUSANDO)
        if (
            c.suspect_id not in SUSPECTS_BY_ID
            or c.weapon_id not in WEAPONS_BY_ID
            or c.room_id not in ROOMS_BY_ID
        ):
            raise fail(ErrorCode.INCOMPLETE, "Escolha um suspeito, uma arma e um cômodo.")

        solution = envelope(state)
        accused = (c.suspect_id, c.weapon_id, c.room_id)
        correct = accused == solution
        d.emit(
            ev.AccusationMade(
                player_id=c.player_id,
                suspect_id=c.suspect_id,
                weapon_id=c.weapon_id,
                room_id=c.room_id,
                private=not correct and not state.settings.public_failed_accusation,
            )
        )
        s, w, r = solution
        if correct:
            d.emit(ev.MatchWon(winner_id=c.player_id, suspect_id=s, weapon_id=w, room_id=r))
            return

        chance = armed.active(state, c.player_id, armed.SECOND_CHANCE)
        if chance is not None:
            # Segunda chance: wrong, but neither out nor shown the envelope.
            d.emit(
                ev.AccusationFailed(player_id=c.player_id),
                ev.EffectTriggered(
                    player_id=c.player_id, kind=armed.SECOND_CHANCE, ability_id=chance[1]
                ),
                ev.AccusationForgiven(player_id=c.player_id),
            )
            self._turns.end_turn(d, "accused")
            return

        d.emit(
            ev.AccusationFailed(player_id=c.player_id),
            ev.EnvelopeRevealed(player_id=c.player_id, suspect_id=s, weapon_id=w, room_id=r),
            ev.PlayerEliminated(player_id=c.player_id),
        )
        suspect = state.suspect_of(c.player_id)
        pos = state.pawn_pos(suspect)
        if not is_room(pos):
            room = PATHFINDER.nearest_room(pos)
            d.emit(ev.PawnMoved(suspect_id=suspect, path=(room,), to=room))

        remaining = [p for p in state.turn_order if state.is_active_participant(p)]
        if not remaining:
            d.emit(ev.MatchEndedNoWinner(suspect_id=s, weapon_id=w, room_id=r))
        elif len(remaining) == 1 and state.settings.last_standing_wins:
            d.emit(
                ev.MatchWon(
                    winner_id=remaining[0],
                    suspect_id=s,
                    weapon_id=w,
                    room_id=r,
                    reason="last_standing",
                )
            )
        else:
            dealer.after_failed_accusation(d)
            self._turns.end_turn(d, "eliminated")
