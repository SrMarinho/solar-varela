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
    # Set by the server when a bot acts for this seat; never settable by clients.
    by_bot: bool = False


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
class JoinAsSpectator(Command):
    name: str


@dataclass(frozen=True, kw_only=True)
class SetSpectating(Command):
    """In the lobby: give up the seat to watch, or take a seat again."""

    spectating: bool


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


@dataclass(frozen=True, kw_only=True)
class PlayAgain(Command):
    pass


@dataclass(frozen=True, kw_only=True)
class AddBot(Command):
    difficulty: str


@dataclass(frozen=True, kw_only=True)
class RemoveBot(Command):
    bot_id: str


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


@dataclass(frozen=True, kw_only=True)
class HandOverToBot(Command):
    """The player lets a bot play their seat until they act again."""


# -- "Habilidades" mode -------------------------------------------------------
@dataclass(frozen=True, kw_only=True)
class AbilityTarget:
    """What an ability is aimed at; which fields matter depends on its ``TargetKind``."""

    player_id: str | None = None
    card_id: str | None = None
    suspect_id: str | None = None
    weapon_id: str | None = None
    room_id: str | None = None
    value: int | None = None
    ability_id: str | None = None


@dataclass(frozen=True, kw_only=True)
class ChooseAbility(Command):
    ability_id: str


@dataclass(frozen=True, kw_only=True)
class UseAbility(Command):
    ability_id: str
    target: AbilityTarget = field(default_factory=AbilityTarget)


# -- synthetic ---------------------------------------------------------------
SYSTEM_PLAYER = "__system__"


@dataclass(frozen=True, kw_only=True)
class TimeoutExpired(Command):
    """Issued by the application layer when a deadline has passed."""

    player_id: str = SYSTEM_PLAYER


@dataclass(frozen=True, kw_only=True)
class TakeOverPlayer(Command):
    """A bot starts playing for a player who stayed disconnected (``bot_on_disconnect``)."""

    player_id: str = SYSTEM_PLAYER
    target_id: str


@dataclass(frozen=True, kw_only=True)
class ResumeControl(Command):
    """The player reconnected: hand the seat back from the bot."""

    player_id: str = SYSTEM_PLAYER
    target_id: str
