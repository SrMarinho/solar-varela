"""Turn lifecycle: start, skip, end, next player, AFK (GDD 3.3, 3.9, 4.2)."""

from __future__ import annotations

from collections.abc import Mapping

from solar_varela.domain import commands as cmd
from solar_varela.domain import events as ev
from solar_varela.domain.abilities import dealer
from solar_varela.domain.board import room_of
from solar_varela.domain.components import PlayerState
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

END_TURN_STATES = (
    TurnState.ESCOLHENDO_MOVIMENTO,
    TurnState.MOVENDO,
    TurnState.NO_COMODO,
    TurnState.NO_CORREDOR,
    TurnState.POS_PALPITE,
)


class TurnSystem(System):
    def handlers(self) -> Mapping[type[cmd.Command], Handler]:
        return {
            cmd.EndTurn: self._end_turn,
            cmd.ReturnFromAway: self._return_from_away,
        }

    # -- commands -----------------------------------------------------------
    def _end_turn(self, d: Decision, c: cmd.EndTurn) -> None:
        turn = require_active_turn(d.state, c.player_id)
        require_turn_state(turn, *END_TURN_STATES)
        self.end_turn(d, "manual")

    def _return_from_away(self, d: Decision, c: cmd.ReturnFromAway) -> None:
        if d.state.status(c.player_id).state is PlayerState.AUSENTE:
            d.emit(ev.PlayerReturned(player_id=c.player_id))
            return
        # The engine already handed a bot-controlled seat back for this command.
        resumed = any(
            isinstance(r.event, ev.PlayerResumedControl) and r.event.player_id == c.player_id
            for r in d.recorded
        )
        if not resumed:
            raise fail(ErrorCode.NOT_ALLOWED, "Você não está ausente.")

    # -- services used by other systems ----------------------------------------
    def start_first_turn(self, d: Decision, player_id: str) -> None:
        self._start(d, player_id, number=1)

    def end_turn(self, d: Decision, reason: str) -> None:
        turn = d.state.turn
        assert turn is not None
        current, number = turn.active_player_id, turn.number
        # Whoever ends a turn still holding the opening offer gets one of the three.
        dealer.auto_choose(d, current)
        d.emit(ev.TurnEnded(player_id=current, reason=reason))
        next_player = self.next_player(d.state, current)
        if next_player is not None:
            self._start(d, next_player, number + 1)

    @staticmethod
    def next_player(state: MatchState, after: str) -> str | None:
        """Next non-eliminated player in seat order (may be ``after`` itself)."""
        order = state.turn_order
        start = order.index(after)
        for offset in range(1, len(order) + 1):
            candidate = order[(start + offset) % len(order)]
            if state.is_active_participant(candidate):
                return candidate
        return None

    def _start(self, d: Decision, player_id: str, number: int) -> None:
        state = d.state
        candidate = player_id
        # Skip away players, unless everybody left is away (avoid an empty loop).
        for _ in range(len(state.turn_order)):
            if state.status(candidate).state is not PlayerState.AUSENTE:
                break
            if self._all_remaining_away(state):
                break
            d.emit(ev.TurnSkipped(player_id=candidate, reason="ausente"))
            following = self.next_player(state, candidate)
            assert following is not None
            candidate = following
        timer = state.settings.turn_timer
        d.emit(
            ev.TurnStarted(
                player_id=candidate,
                number=number,
                started_at=d.now,
                deadline=d.now + timer if timer else None,
                started_in_room=room_of(state.pawn_pos(state.suspect_of(candidate))),
            )
        )

    @staticmethod
    def _all_remaining_away(state: MatchState) -> bool:
        return all(
            state.status(p).state is PlayerState.AUSENTE
            for p in state.turn_order
            if state.is_active_participant(p)
        )
