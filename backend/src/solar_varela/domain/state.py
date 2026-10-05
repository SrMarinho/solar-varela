"""Match aggregate state: the ECS world plus match-level metadata (GDD 4)."""

from __future__ import annotations

import copy
from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any

from solar_varela.domain.components import (
    BotControl,
    CardLocation,
    CardPlace,
    LobbySeat,
    Pawn,
    PlayerInfo,
    PlayerState,
    PlayerStatus,
    Position,
)
from solar_varela.domain.ecs import EntityId, World
from solar_varela.domain.settings import RoomSettings


class MatchPhase(StrEnum):
    LOBBY = "lobby"
    EM_ANDAMENTO = "em_andamento"
    FINALIZADA = "finalizada"
    ENCERRADA = "encerrada"


class TurnState(StrEnum):
    ESCOLHENDO_MOVIMENTO = "escolhendo_movimento"
    MOVENDO = "movendo"
    NO_COMODO = "no_comodo"
    NO_CORREDOR = "no_corredor"
    AGUARDANDO_REFUTACAO = "aguardando_refutacao"
    POS_PALPITE = "pos_palpite"
    ACUSANDO = "acusando"


@dataclass(slots=True)
class TurnInfo:
    active_player_id: str
    number: int
    state: TurnState
    started_at: float
    deadline: float | None
    started_in_room: str | None = None
    dice: tuple[int, int] | None = None
    has_suggested: bool = False
    accusation_deadline: float | None = None
    return_to: TurnState | None = None
    # Extra squares on top of the dice (abilities mode).
    bonus: int = 0
    # Chave mestra: the pawn was carried to a room and may not suggest this turn.
    suggestion_barred: bool = False


@dataclass(slots=True)
class RefutationInfo:
    suggester_id: str
    suspect_id: str
    weapon_id: str
    room_id: str
    refuter_id: str
    options: tuple[str, ...]
    deadline: float


@dataclass(slots=True)
class Outcome:
    winner_id: str | None
    reason: str


@dataclass(slots=True)
class MatchState:
    match_id: str
    seed: int
    created_at: float
    world: World = field(default_factory=World)
    version: int = 0
    round_start_version: int = 0
    phase: MatchPhase = MatchPhase.LOBBY
    settings: RoomSettings = field(default_factory=RoomSettings)
    host_id: str | None = None
    turn_order: tuple[str, ...] = ()
    turn: TurnInfo | None = None
    refutation: RefutationInfo | None = None
    outcome: Outcome | None = None
    next_seat: int = 0
    # People watching without a seat: id -> name. Kept out of the world, so a new round
    # (which rebuilds the world) keeps them.
    spectators: dict[str, str] = field(default_factory=dict)

    # -- helpers used by systems and projection --------------------------
    @staticmethod
    def player_entity(player_id: str) -> EntityId:
        return f"player:{player_id}"

    @staticmethod
    def pawn_entity(suspect_id: str) -> EntityId:
        return f"pawn:{suspect_id}"

    @staticmethod
    def weapon_entity(weapon_id: str) -> EntityId:
        return f"weapon:{weapon_id}"

    @staticmethod
    def card_entity(card_id: str) -> EntityId:
        return f"card:{card_id}"

    def players(self) -> list[PlayerInfo]:
        """Players ordered by seat."""
        return sorted((info for _, info in self.world.query(PlayerInfo)), key=lambda p: p.seat)

    def is_spectator(self, player_id: str) -> bool:
        return player_id in self.spectators

    def is_member(self, player_id: str) -> bool:
        """Seated player or spectator."""
        return self.has_player(player_id) or self.is_spectator(player_id)

    def has_player(self, player_id: str) -> bool:
        return self.world.has(self.player_entity(player_id), PlayerInfo)

    def player(self, player_id: str) -> PlayerInfo:
        return self.world.get(self.player_entity(player_id), PlayerInfo)

    def lobby_seat(self, player_id: str) -> LobbySeat:
        return self.world.get(self.player_entity(player_id), LobbySeat)

    def status(self, player_id: str) -> PlayerStatus:
        return self.world.get(self.player_entity(player_id), PlayerStatus)

    def suspect_of(self, player_id: str) -> str:
        suspect = self.lobby_seat(player_id).suspect_id
        assert suspect is not None
        return suspect

    def controller_of(self, suspect_id: str) -> str | None:
        for entity, seat in self.world.query(LobbySeat):
            if seat.suspect_id == suspect_id:
                return self.world.get(entity, PlayerInfo).player_id
        return None

    def pawn_pos(self, suspect_id: str) -> str:
        return self.world.get(self.pawn_entity(suspect_id), Position).pos

    def pawn_positions(self) -> dict[str, str]:
        return {pawn.suspect_id: pos.pos for _, pawn, pos in self.world.query2(Pawn, Position)}

    def hand(self, player_id: str) -> list[str]:
        return [
            entity.removeprefix("card:")
            for entity, loc in self.world.query(CardLocation)
            if loc.place == CardPlace.HAND and loc.owner == player_id
        ]

    def cards_at(self, place: CardPlace) -> list[str]:
        return [
            entity.removeprefix("card:")
            for entity, loc in self.world.query(CardLocation)
            if loc.place == place
        ]

    def bot_of(self, player_id: str) -> BotControl | None:
        return self.world.try_get(self.player_entity(player_id), BotControl)

    def is_bot(self, player_id: str) -> bool:
        """A pure bot seat (added in the lobby), not a human under takeover."""
        bot = self.bot_of(player_id)
        return bot is not None and not bot.takeover

    def humans(self) -> list[PlayerInfo]:
        return [p for p in self.players() if not self.is_bot(p.player_id)]

    def is_active_participant(self, player_id: str) -> bool:
        return self.status(player_id).state in (PlayerState.ATIVO, PlayerState.AUSENTE)

    def clone(self) -> MatchState:
        return copy.deepcopy(self)

    # -- serialization ----------------------------------------------------
    def to_dict(self) -> dict[str, Any]:
        return {
            "match_id": self.match_id,
            "seed": self.seed,
            "created_at": self.created_at,
            "world": self.world.to_dict(),
            "version": self.version,
            "round_start_version": self.round_start_version,
            "phase": self.phase.value,
            "settings": self.settings.to_dict(),
            "host_id": self.host_id,
            "turn_order": list(self.turn_order),
            "turn": asdict(self.turn) if self.turn else None,
            "refutation": asdict(self.refutation) if self.refutation else None,
            "outcome": asdict(self.outcome) if self.outcome else None,
            "next_seat": self.next_seat,
            "spectators": dict(self.spectators),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> MatchState:
        turn = data["turn"]
        refutation = data["refutation"]
        outcome = data["outcome"]
        return cls(
            match_id=data["match_id"],
            seed=data["seed"],
            created_at=data["created_at"],
            world=World.from_dict(data["world"]),
            version=data["version"],
            round_start_version=data.get("round_start_version", 0),
            phase=MatchPhase(data["phase"]),
            settings=RoomSettings.from_dict(data["settings"]),
            host_id=data["host_id"],
            turn_order=tuple(data["turn_order"]),
            turn=_turn_from_dict(turn) if turn else None,
            refutation=_refutation_from_dict(refutation) if refutation else None,
            outcome=Outcome(**outcome) if outcome else None,
            next_seat=data["next_seat"],
            spectators=dict(data.get("spectators", {})),
        )


def _turn_from_dict(data: dict[str, Any]) -> TurnInfo:
    return TurnInfo(
        active_player_id=data["active_player_id"],
        number=data["number"],
        state=TurnState(data["state"]),
        started_at=data["started_at"],
        deadline=data["deadline"],
        started_in_room=data["started_in_room"],
        dice=tuple(data["dice"]) if data["dice"] else None,
        has_suggested=data["has_suggested"],
        accusation_deadline=data["accusation_deadline"],
        return_to=TurnState(data["return_to"]) if data["return_to"] else None,
        bonus=data.get("bonus", 0),
        suggestion_barred=data.get("suggestion_barred", False),
    )


def _refutation_from_dict(data: dict[str, Any]) -> RefutationInfo:
    return RefutationInfo(**{**data, "options": tuple(data["options"])})
