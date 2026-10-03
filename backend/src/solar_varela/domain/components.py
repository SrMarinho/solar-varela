"""ECS components. Pure data; systems hold the rules."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from solar_varela.domain.ecs import Component


class PlayerState(StrEnum):
    ATIVO = "ativo"
    ELIMINADO = "eliminado"
    AUSENTE = "ausente"
    VENCEDOR = "vencedor"


class CardPlace(StrEnum):
    ENVELOPE = "envelope"
    HAND = "hand"
    PUBLIC = "public"


# -- players ---------------------------------------------------------------
@dataclass(slots=True)
class PlayerInfo(Component):
    player_id: str
    name: str
    seat: int


class BotDifficulty(StrEnum):
    FACIL = "facil"
    NORMAL = "normal"


@dataclass(slots=True)
class BotControl(Component):
    """The server plays this seat: a bot added in the lobby, or one standing in for a
    disconnected player (``takeover``) until they come back."""

    difficulty: BotDifficulty = BotDifficulty.NORMAL
    takeover: bool = False
    # The person asked for it ("deixar um bot jogar por mim"): not undone on reconnect.
    voluntary: bool = False

    def __post_init__(self) -> None:
        self.difficulty = BotDifficulty(self.difficulty)


@dataclass(slots=True)
class LobbySeat(Component):
    suspect_id: str | None = None
    ready: bool = False


@dataclass(slots=True)
class PlayerStatus(Component):
    state: PlayerState = PlayerState.ATIVO
    consecutive_timeouts: int = 0
    has_accused: bool = False

    def __post_init__(self) -> None:
        self.state = PlayerState(self.state)


@dataclass(slots=True)
class TurnFlags(Component):
    """Per-player flags that survive between turns."""

    transported: bool = False
    suggestion_lock_room: str | None = None


@dataclass(slots=True)
class SeenCards(Component):
    """Cards shown to this player during refutations: (card_id, from_player_id, turn)."""

    entries: tuple[tuple[str, str, int], ...] = field(default_factory=tuple)


@dataclass(slots=True)
class KnownEnvelope(Component):
    """Envelope revealed privately to a player after a failed accusation."""

    suspect_id: str
    weapon_id: str
    room_id: str


# -- board pieces ------------------------------------------------------------
@dataclass(slots=True)
class Pawn(Component):
    suspect_id: str


@dataclass(slots=True)
class WeaponToken(Component):
    weapon_id: str


@dataclass(slots=True)
class Position(Component):
    pos: str


# -- cards -------------------------------------------------------------------
@dataclass(slots=True)
class Card(Component):
    card_id: str
    kind: str


@dataclass(slots=True)
class CardLocation(Component):
    place: CardPlace
    owner: str | None = None

    def __post_init__(self) -> None:
        self.place = CardPlace(self.place)
