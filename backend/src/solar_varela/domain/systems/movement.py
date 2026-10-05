"""Movement: dice, path, secret passage, stay (GDD 3.4)."""

from __future__ import annotations

from collections.abc import Mapping

from solar_varela.domain import commands as cmd
from solar_varela.domain import events as ev
from solar_varela.domain.abilities import armed
from solar_varela.domain.board import BOARD, PATHFINDER, Pos, is_room, room_of, room_pos
from solar_varela.domain.catalog import DICE_FACES
from solar_varela.domain.components import TurnFlags
from solar_varela.domain.errors import ErrorCode
from solar_varela.domain.state import MatchState, TurnInfo, TurnState
from solar_varela.domain.systems.base import (
    Decision,
    Handler,
    System,
    fail,
    require_active_turn,
    require_turn_state,
)


def steps(turn: TurnInfo) -> int:
    """Squares the active player may walk: the dice plus any ability bonus."""
    assert turn.dice is not None
    return sum(turn.dice) + turn.bonus


class MovementRules:
    """Read-only movement queries, shared by the system and the affordances."""

    @staticmethod
    def occupied_tiles(state: MatchState, mover_suspect: str) -> set[Pos]:
        """Corridor tiles holding another pawn: nobody may stop on them."""
        return {
            pos
            for suspect, pos in state.pawn_positions().items()
            if suspect != mover_suspect and not is_room(pos)
        }

    @classmethod
    def blocked_tiles(cls, state: MatchState, mover_suspect: str) -> set[Pos]:
        """Tiles the path cannot cross (Passos leves walks through pawns), plus rooms
        someone else locked with Porta trancada."""
        mover = state.controller_of(mover_suspect)
        locked = {
            room_pos(effect[2])
            for owner, effect in armed.everyone(state, armed.LOCKED_DOOR)
            if owner != mover
        }
        if mover is not None and armed.active(state, mover, armed.WALK_THROUGH):
            return locked
        return locked | cls.occupied_tiles(state, mover_suspect)

    def reachable(self, state: MatchState, player_id: str) -> dict[Pos, tuple[Pos, ...]]:
        turn = state.turn
        if turn is None or turn.dice is None:
            return {}
        suspect = state.suspect_of(player_id)
        paths = PATHFINDER.reachable(
            state.pawn_pos(suspect), steps(turn), self.blocked_tiles(state, suspect)
        )
        occupied = self.occupied_tiles(state, suspect)
        return {pos: path for pos, path in paths.items() if pos not in occupied}

    @staticmethod
    def passage_target(state: MatchState, player_id: str) -> str | None:
        room = room_of(state.pawn_pos(state.suspect_of(player_id)))
        if room is None or armed.passages_locked(state, player_id):
            return None
        return BOARD.secret_passage(room)

    @staticmethod
    def can_stay(state: MatchState, player_id: str) -> bool:
        flags = state.world.get(state.player_entity(player_id), TurnFlags)
        return flags.transported and is_room(state.pawn_pos(state.suspect_of(player_id)))


class MovementSystem(System):
    def __init__(self, rules: MovementRules) -> None:
        self._rules = rules

    def handlers(self) -> Mapping[type[cmd.Command], Handler]:
        return {
            cmd.RollDice: self._roll,
            cmd.MoveTo: self._move,
            cmd.UseSecretPassage: self._passage,
            cmd.StayInRoom: self._stay,
        }

    def _roll(self, d: Decision, c: cmd.RollDice) -> None:
        turn = require_active_turn(d.state, c.player_id)
        require_turn_state(turn, TurnState.ESCOLHENDO_MOVIMENTO)
        dice = (d.rng.randint(1, DICE_FACES), d.rng.randint(1, DICE_FACES))
        d.emit(ev.DiceRolled(player_id=c.player_id, dice=dice))
        delay = armed.active(d.state, c.player_id, armed.DELAY)
        if delay is not None:
            # Atraso: only the first die counts.
            d.emit(
                ev.EffectTriggered(player_id=c.player_id, kind=armed.DELAY, ability_id=delay[1]),
                ev.MovementBonus(player_id=c.player_id, amount=-dice[1]),
            )

    def _move(self, d: Decision, c: cmd.MoveTo) -> None:
        state = d.state
        turn = require_active_turn(state, c.player_id)
        require_turn_state(turn, TurnState.MOVENDO)
        assert turn.dice is not None
        suspect = state.suspect_of(c.player_id)
        start = state.pawn_pos(suspect)
        error = PATHFINDER.validate(
            start, c.path, steps(turn), self._rules.blocked_tiles(state, suspect)
        )
        if error == "TOO_FAR":
            raise fail(ErrorCode.TOO_FAR, "Caminho maior que o valor dos dados.")
        if error == "BLOCKED" and is_room(c.path[-1]):
            raise fail(ErrorCode.BLOCKED, "Esse cômodo está trancado.")
        if error == "BLOCKED":
            raise fail(ErrorCode.BLOCKED, "Caminho bloqueado por outro peão.")
        if error is not None:
            raise fail(ErrorCode.INVALID_PATH, "Caminho inválido.")
        if c.path[-1] in self._rules.occupied_tiles(state, suspect):
            raise fail(ErrorCode.BLOCKED, "Já há um peão nessa casa.")
        d.emit(ev.PawnMoved(suspect_id=suspect, path=tuple(c.path), to=c.path[-1]))

    def _passage(self, d: Decision, c: cmd.UseSecretPassage) -> None:
        state = d.state
        turn = require_active_turn(state, c.player_id)
        require_turn_state(turn, TurnState.ESCOLHENDO_MOVIMENTO)
        target = self._rules.passage_target(state, c.player_id)
        if target is None:
            raise fail(ErrorCode.NO_PASSAGE, "Não há passagem secreta aqui.")
        suspect = state.suspect_of(c.player_id)
        origin = room_of(state.pawn_pos(suspect))
        assert origin is not None
        d.emit(
            ev.SecretPassageUsed(
                player_id=c.player_id, suspect_id=suspect, from_room=origin, to_room=target
            )
        )

    def _stay(self, d: Decision, c: cmd.StayInRoom) -> None:
        state = d.state
        turn = require_active_turn(state, c.player_id)
        require_turn_state(turn, TurnState.ESCOLHENDO_MOVIMENTO)
        if not self._rules.can_stay(state, c.player_id):
            raise fail(ErrorCode.NOT_ALLOWED, "Só é possível permanecer se foi transportado.")
        room = room_of(state.pawn_pos(state.suspect_of(c.player_id)))
        assert room is not None
        d.emit(ev.StayedInRoom(player_id=c.player_id, room_id=room))
