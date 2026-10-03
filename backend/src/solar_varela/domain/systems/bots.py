"""Bot takeover of disconnected players (GDD 3.9, ``bot_on_disconnect``)."""

from __future__ import annotations

from collections.abc import Mapping

from solar_varela.domain import commands as cmd
from solar_varela.domain import events as ev
from solar_varela.domain.errors import ErrorCode
from solar_varela.domain.state import MatchPhase, MatchState
from solar_varela.domain.systems.base import Decision, Handler, System, fail, require_phase


class BotSystem(System):
    def handlers(self) -> Mapping[type[cmd.Command], Handler]:
        return {
            cmd.TakeOverPlayer: self._take_over,
            cmd.ResumeControl: self._resume,
            cmd.HandOverToBot: self._hand_over,
        }

    def _take_over(self, d: Decision, c: cmd.TakeOverPlayer) -> None:
        state = d.state
        require_phase(state, MatchPhase.EM_ANDAMENTO)
        if not state.settings.bot_on_disconnect:
            raise fail(ErrorCode.NOT_ALLOWED, "Substituição por bot desligada nesta sala.")
        if not state.has_player(c.target_id) or state.bot_of(c.target_id) is not None:
            raise fail(ErrorCode.NOT_ALLOWED, "Jogador já controlado por bot.")
        if not state.is_active_participant(c.target_id):
            raise fail(ErrorCode.NOT_ALLOWED, "Jogador fora da partida.")
        d.emit(ev.BotTookOver(player_id=c.target_id))

    def _hand_over(self, d: Decision, c: cmd.HandOverToBot) -> None:
        state = d.state
        require_phase(state, MatchPhase.EM_ANDAMENTO)
        if not self.can_hand_over(state, c.player_id):
            raise fail(ErrorCode.NOT_ALLOWED, "Um bot já está jogando por você.")
        d.emit(ev.BotTookOver(player_id=c.player_id, voluntary=True))

    @staticmethod
    def can_hand_over(state: MatchState, player_id: str) -> bool:
        return (
            state.phase is MatchPhase.EM_ANDAMENTO
            and state.bot_of(player_id) is None
            and state.is_active_participant(player_id)
        )

    def _resume(self, d: Decision, c: cmd.ResumeControl) -> None:
        if not self.under_takeover(d.state, c.target_id):
            raise fail(ErrorCode.NOT_ALLOWED, "Jogador não está sob controle de bot.")
        d.emit(ev.PlayerResumedControl(player_id=c.target_id))

    @staticmethod
    def under_takeover(state: MatchState, player_id: str) -> bool:
        bot = state.bot_of(player_id) if state.has_player(player_id) else None
        return bot is not None and bot.takeover
