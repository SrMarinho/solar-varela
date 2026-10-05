"""Domain events (GDD 5.2) and their visibility scope (GDD 5.3).

Every event declares its audience:
- ``None``         -> public (everyone in the match);
- ``frozenset()``  -> server only (never projected);
- ``{ids}``        -> only those players.
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass
from typing import Any, ClassVar

Audience = frozenset[str] | None
SERVER_ONLY: frozenset[str] = frozenset()


@dataclass(frozen=True, kw_only=True)
class Event:
    registry: ClassVar[dict[str, type[Event]]] = {}

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        Event.registry[cls.__name__] = cls

    @property
    def type(self) -> str:
        return type(self).__name__

    def audience(self) -> Audience:
        return None

    def payload(self) -> dict[str, Any]:
        return dataclasses.asdict(self)

    @classmethod
    def from_payload(cls, type_name: str, payload: dict[str, Any]) -> Event:
        kind = cls.registry[type_name]
        return kind(**{k: _freeze(v) for k, v in payload.items()})


def _freeze(value: Any) -> Any:
    if isinstance(value, list):
        return tuple(_freeze(v) for v in value)
    return value


@dataclass(frozen=True, slots=True)
class RecordedEvent:
    version: int
    at: float
    event: Event


# -- lobby -------------------------------------------------------------------
@dataclass(frozen=True, kw_only=True)
class MatchCreated(Event):
    host_id: str
    settings: dict[str, Any]


@dataclass(frozen=True, kw_only=True)
class PlayerJoined(Event):
    player_id: str
    name: str
    seat: int


@dataclass(frozen=True, kw_only=True)
class BotJoined(Event):
    player_id: str
    name: str
    seat: int
    difficulty: str


@dataclass(frozen=True, kw_only=True)
class PlayerLeft(Event):
    player_id: str


@dataclass(frozen=True, kw_only=True)
class SpectatorJoined(Event):
    player_id: str
    name: str


@dataclass(frozen=True, kw_only=True)
class SpectatorLeft(Event):
    player_id: str


@dataclass(frozen=True, kw_only=True)
class HostChanged(Event):
    player_id: str


@dataclass(frozen=True, kw_only=True)
class SuspectPicked(Event):
    player_id: str
    suspect_id: str | None


@dataclass(frozen=True, kw_only=True)
class ReadyChanged(Event):
    player_id: str
    ready: bool


@dataclass(frozen=True, kw_only=True)
class SettingsUpdated(Event):
    settings: dict[str, Any]


@dataclass(frozen=True, kw_only=True)
class MatchClosed(Event):
    reason: str


@dataclass(frozen=True, kw_only=True)
class LobbyReopened(Event):
    pass


# -- setup -------------------------------------------------------------------
@dataclass(frozen=True, kw_only=True)
class MatchStarted(Event):
    turn_order: tuple[str, ...]
    public_cards: tuple[str, ...]
    pawns: dict[str, str]
    weapons: dict[str, str]
    hand_sizes: dict[str, int]


@dataclass(frozen=True, kw_only=True)
class EnvelopeSealed(Event):
    suspect_id: str
    weapon_id: str
    room_id: str

    def audience(self) -> Audience:
        return SERVER_ONLY


@dataclass(frozen=True, kw_only=True)
class HandDealt(Event):
    player_id: str
    cards: tuple[str, ...]

    def audience(self) -> Audience:
        return frozenset({self.player_id})


# -- turn --------------------------------------------------------------------
@dataclass(frozen=True, kw_only=True)
class TurnStarted(Event):
    player_id: str
    number: int
    started_at: float
    deadline: float | None
    started_in_room: str | None


@dataclass(frozen=True, kw_only=True)
class TurnSkipped(Event):
    player_id: str
    reason: str


@dataclass(frozen=True, kw_only=True)
class TurnEnded(Event):
    player_id: str
    reason: str


@dataclass(frozen=True, kw_only=True)
class TurnTimedOut(Event):
    player_id: str
    consecutive: int


@dataclass(frozen=True, kw_only=True)
class TurnDeadlineExtended(Event):
    deadline: float


@dataclass(frozen=True, kw_only=True)
class PlayerWentAway(Event):
    player_id: str


@dataclass(frozen=True, kw_only=True)
class PlayerReturned(Event):
    player_id: str


@dataclass(frozen=True, kw_only=True)
class BotTookOver(Event):
    player_id: str
    voluntary: bool = False


@dataclass(frozen=True, kw_only=True)
class PlayerResumedControl(Event):
    player_id: str


# -- movement ----------------------------------------------------------------
@dataclass(frozen=True, kw_only=True)
class DiceRolled(Event):
    player_id: str
    dice: tuple[int, int]


@dataclass(frozen=True, kw_only=True)
class PawnMoved(Event):
    suspect_id: str
    path: tuple[str, ...]
    to: str


@dataclass(frozen=True, kw_only=True)
class SecretPassageUsed(Event):
    player_id: str
    suspect_id: str
    from_room: str
    to_room: str


@dataclass(frozen=True, kw_only=True)
class StayedInRoom(Event):
    player_id: str
    room_id: str


# -- suggestion / refutation -------------------------------------------------
@dataclass(frozen=True, kw_only=True)
class SuggestionMade(Event):
    player_id: str
    suspect_id: str
    weapon_id: str
    room_id: str
    # Cortina de fumaça: only the suggester (and, privately, the refuter) knows the trio.
    hidden: bool = False
    # Palpite à distância: made from elsewhere; no piece moves, no room lock follows.
    remote: bool = False

    def audience(self) -> Audience:
        return frozenset({self.player_id}) if self.hidden else None


@dataclass(frozen=True, kw_only=True)
class SuggestionHidden(Event):
    """Cortina de fumaça: the table sees that a suggestion was made, not which."""

    player_id: str


@dataclass(frozen=True, kw_only=True)
class RefutationSkipped(Event):
    """Álibi: this player passed without saying whether they could refute."""

    player_id: str


@dataclass(frozen=True, kw_only=True)
class PawnSummoned(Event):
    suspect_id: str
    from_pos: str
    to_room: str


@dataclass(frozen=True, kw_only=True)
class WeaponMoved(Event):
    weapon_id: str
    from_pos: str
    to_room: str


@dataclass(frozen=True, kw_only=True)
class PlayerCouldNotRefute(Event):
    player_id: str


@dataclass(frozen=True, kw_only=True)
class RefutationRequested(Event):
    refuter_id: str
    suggester_id: str
    suspect_id: str
    weapon_id: str
    room_id: str
    deadline: float


@dataclass(frozen=True, kw_only=True)
class RefutationOptions(Event):
    refuter_id: str
    options: tuple[str, ...]

    def audience(self) -> Audience:
        return frozenset({self.refuter_id})


@dataclass(frozen=True, kw_only=True)
class CardRevealed(Event):
    card_id: str
    refuter_id: str
    suggester_id: str
    turn: int
    automatic: bool = False
    # Why it was automatic: "single" (only one matching card) or "timeout".
    reason: str = ""

    def audience(self) -> Audience:
        return frozenset({self.refuter_id, self.suggester_id})


@dataclass(frozen=True, kw_only=True)
class CardShown(Event):
    refuter_id: str
    suggester_id: str


@dataclass(frozen=True, kw_only=True)
class SuggestionUnrefuted(Event):
    suggester_id: str


# -- accusation / end --------------------------------------------------------
@dataclass(frozen=True, kw_only=True)
class AccusationOpened(Event):
    player_id: str
    deadline: float


@dataclass(frozen=True, kw_only=True)
class AccusationCancelled(Event):
    player_id: str
    timed_out: bool = False


@dataclass(frozen=True, kw_only=True)
class AccusationMade(Event):
    player_id: str
    suspect_id: str
    weapon_id: str
    room_id: str
    private: bool = False

    def audience(self) -> Audience:
        return frozenset({self.player_id}) if self.private else None


@dataclass(frozen=True, kw_only=True)
class AccusationFailed(Event):
    player_id: str


@dataclass(frozen=True, kw_only=True)
class EnvelopeRevealed(Event):
    player_id: str
    suspect_id: str
    weapon_id: str
    room_id: str

    def audience(self) -> Audience:
        return frozenset({self.player_id})


@dataclass(frozen=True, kw_only=True)
class PlayerEliminated(Event):
    player_id: str


@dataclass(frozen=True, kw_only=True)
class MatchWon(Event):
    winner_id: str
    suspect_id: str
    weapon_id: str
    room_id: str
    reason: str = "accusation"


@dataclass(frozen=True, kw_only=True)
class MatchEndedNoWinner(Event):
    suspect_id: str
    weapon_id: str
    room_id: str
    reason: str = "all_eliminated"


# -- "Habilidades" mode -------------------------------------------------------
@dataclass(frozen=True, kw_only=True)
class AbilitiesOffered(Event):
    player_id: str
    options: tuple[str, ...]

    def audience(self) -> Audience:
        return frozenset({self.player_id})


@dataclass(frozen=True, kw_only=True)
class AbilityChosen(Event):
    player_id: str
    ability_id: str
    automatic: bool = False

    def audience(self) -> Audience:
        return frozenset({self.player_id})


@dataclass(frozen=True, kw_only=True)
class AbilityDrawn(Event):
    """An ability drawn without choice: after a failed accusation, or by an ability."""

    player_id: str
    ability_id: str
    reason: str
    # Set when the new ability takes the place of one given up (Troca).
    replaces: str = ""

    def audience(self) -> Audience:
        return frozenset({self.player_id})


@dataclass(frozen=True, kw_only=True)
class AbilitiesDealt(Event):
    """Public side of a round of draws: who got one more ability, not which."""

    player_ids: tuple[str, ...]
    reason: str


@dataclass(frozen=True, kw_only=True)
class AbilityUsed(Event):
    """Public: who used which ability, and on whom. What it revealed stays private."""

    player_id: str
    ability_id: str
    # Recorded so a replay never depends on later catalog tuning.
    cost: int
    cooldown: int
    target_player_id: str = ""


@dataclass(frozen=True, kw_only=True)
class IntuitionChanged(Event):
    player_id: str
    delta: int
    reason: str


@dataclass(frozen=True, kw_only=True)
class EffectArmed(Event):
    player_id: str
    kind: str
    ability_id: str
    target: str = ""
    expires_at: int = 0

    def audience(self) -> Audience:
        return frozenset({self.player_id})


@dataclass(frozen=True, kw_only=True)
class EffectTriggered(Event):
    """An armed effect changed the game. ``consumed`` effects are spent by it."""

    player_id: str
    kind: str
    ability_id: str
    consumed: bool = True


@dataclass(frozen=True, kw_only=True)
class CardDisclosed(Event):
    """A card shown to one player by an ability (``from_player_id`` empty if no one)."""

    player_id: str
    card_id: str
    from_player_id: str
    ability_id: str

    def audience(self) -> Audience:
        return frozenset({self.player_id})


@dataclass(frozen=True, kw_only=True)
class QueryAnswered(Event):
    player_id: str
    ability_id: str
    about_player_id: str
    card_id: str
    answer: bool

    def audience(self) -> Audience:
        return frozenset({self.player_id})


@dataclass(frozen=True, kw_only=True)
class CardLocated(Event):
    """Who holds a card (``holder_id`` empty: no one, so it is in the envelope)."""

    player_id: str
    ability_id: str
    card_id: str
    holder_id: str

    def audience(self) -> Audience:
        return frozenset({self.player_id})


@dataclass(frozen=True, kw_only=True)
class RefutersKnown(Event):
    """Leitura labial: everyone who could refute the suggestion just made."""

    player_id: str
    refuter_ids: tuple[str, ...]

    def audience(self) -> Audience:
        return frozenset({self.player_id})


@dataclass(frozen=True, kw_only=True)
class SuggestionLockLifted(Event):
    """Insistência: may suggest again in the room of the previous turn."""

    player_id: str


@dataclass(frozen=True, kw_only=True)
class SuggestionGranted(Event):
    """Segundo palpite: one more suggestion this turn."""

    player_id: str


@dataclass(frozen=True, kw_only=True)
class AbilityBlocked(Event):
    """An ability aimed at a protected player fizzled (Disfarce, Contraespionagem)."""

    player_id: str
    ability_id: str
    by_player_id: str
    blocker_id: str


@dataclass(frozen=True, kw_only=True)
class CooldownReduced(Event):
    """Inspiração: the other abilities of this player recharge sooner."""

    player_id: str
    amount: int
    except_id: str

    def audience(self) -> Audience:
        return frozenset({self.player_id})


@dataclass(frozen=True, kw_only=True)
class IntuitionCapRaised(Event):
    player_id: str
    amount: int


@dataclass(frozen=True, kw_only=True)
class SuggestionBarred(Event):
    """Chave mestra: no suggestion this turn."""

    player_id: str


@dataclass(frozen=True, kw_only=True)
class HandProfiled(Event):
    player_id: str
    about_player_id: str
    suspects: int
    weapons: int
    rooms: int

    def audience(self) -> Audience:
        return frozenset({self.player_id})


@dataclass(frozen=True, kw_only=True)
class TheoryScored(Event):
    player_id: str
    suspect_id: str
    weapon_id: str
    room_id: str
    hits: int

    def audience(self) -> Audience:
        return frozenset({self.player_id})


@dataclass(frozen=True, kw_only=True)
class MovementBonus(Event):
    player_id: str
    amount: int


@dataclass(frozen=True, kw_only=True)
class MovementForfeited(Event):
    player_id: str


@dataclass(frozen=True, kw_only=True)
class AccusationForgiven(Event):
    """Segunda chance: a wrong accusation that neither eliminates nor reveals."""

    player_id: str
