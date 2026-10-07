"""Room settings chosen by the host (GDD 10.2)."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from solar_varela.domain.abilities.catalog import MODE_CLASSIC, MODES
from solar_varela.domain.errors import DomainError, ErrorCode

TURN_TIMER_OPTIONS: tuple[int | None, ...] = (60, 90, 120, None)
REFUTE_TIMER_OPTIONS: tuple[int, ...] = (15, 30, 60)


@dataclass(frozen=True, slots=True)
class RoomSettings:
    turn_timer: int | None = 90
    refute_timer: int = 30
    auto_refute_single: bool = True
    public_failed_accusation: bool = True
    last_standing_wins: bool = False
    # A bot plays for whoever stays disconnected past the reconnect grace (GDD 3.9).
    bot_on_disconnect: bool = False
    # "Modo transmissão": spectators see every hand, ability and the envelope even with
    # people seated (GDD 5.3). Off by default: a seated player could peek as a spectator.
    broadcast: bool = False
    # "classico" or "habilidades" (abilities paid with Intuição).
    mode: str = MODE_CLASSIC

    def __post_init__(self) -> None:
        if self.turn_timer not in TURN_TIMER_OPTIONS:
            raise DomainError(ErrorCode.INVALID_SETTINGS, "Tempo de turno inválido.")
        if self.refute_timer not in REFUTE_TIMER_OPTIONS:
            raise DomainError(ErrorCode.INVALID_SETTINGS, "Tempo de refutação inválido.")
        if self.mode not in MODES:
            raise DomainError(ErrorCode.INVALID_SETTINGS, "Modo de jogo inválido.")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RoomSettings:
        return cls(**data)
