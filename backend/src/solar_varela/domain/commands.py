"""Commands accepted by the engine (GDD 5.1).

``now`` is injected by the application layer (the engine has no clock).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, kw_only=True)
class Command:
    player_id: str
    now: float


# -- lobby -------------------------------------------------------------------
@dataclass(frozen=True, kw_only=True)
class CreateMatch(Command):
    """Bootstraps the lobby with its host (first event of every match)."""

    name: str
    settings: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, kw_only=True)
class JoinLobby(Command):
    name: str


@dataclass(frozen=True, kw_only=True)
class LeaveMatch(Command):
    pass


@dataclass(frozen=True, kw_only=True)
class PickSuspect(Command):
    suspect_id: str | None


@dataclass(frozen=True, kw_only=True)
class SetReady(Command):
    ready: bool


@dataclass(frozen=True, kw_only=True)
class UpdateSettings(Command):
    settings: dict[str, Any]


@dataclass(frozen=True, kw_only=True)
class StartMatch(Command):
    pass


# -- turn --------------------------------------------------------------------
@dataclass(frozen=True, kw_only=True)
class RollDice(Command):
    pass


@dataclass(frozen=True, kw_only=True)
class MoveTo(Command):
    path: tuple[str, ...]


@dataclass(frozen=True, kw_only=True)
class UseSecretPassage(Command):
    pass


@dataclass(frozen=True, kw_only=True)
class StayInRoom(Command):
    pass


@dataclass(frozen=True, kw_only=True)
class MakeSuggestion(Command):
    suspect_id: str
    weapon_id: str


@dataclass(frozen=True, kw_only=True)
class ShowCard(Command):
    card_id: str


@dataclass(frozen=True, kw_only=True)
class OpenAccusation(Command):
    pass


@dataclass(frozen=True, kw_only=True)
class ConfirmAccusation(Command):
    suspect_id: str
    weapon_id: str
    room_id: str


@dataclass(frozen=True, kw_only=True)
class CancelAccusation(Command):
    pass


@dataclass(frozen=True, kw_only=True)
class EndTurn(Command):
    pass


@dataclass(frozen=True, kw_only=True)
class ReturnFromAway(Command):
    pass


# -- synthetic ---------------------------------------------------------------
SYSTEM_PLAYER = "__system__"


@dataclass(frozen=True, kw_only=True)
class TimeoutExpired(Command):
    """Issued by the application layer when a deadline has passed."""

    player_id: str = SYSTEM_PLAYER
