"""Ports (interfaces) the application depends on. Infrastructure implements them (DIP)."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Protocol

from solar_varela.domain.events import RecordedEvent
from solar_varela.domain.state import MatchState

# ``events_since`` returns at most this many events per call (page with ``since``).
MAX_EVENTS_PER_READ = 2000


@dataclass(frozen=True, slots=True)
class PlayerRecord:
    player_id: str
    match_id: str
    last_seen: float
    last_client_seq: int


class Clock(Protocol):
    def now(self) -> float: ...


class TokenService(Protocol):
    def issue(self) -> tuple[str, str]:
        """Return ``(token, token_hash)``. Only the hash is stored."""
        ...

    def hash(self, token: str) -> str: ...


class IdGenerator(Protocol):
    def new_id(self) -> str: ...

    def new_code(self) -> str: ...

    def new_seed(self) -> int: ...


class MatchRepository(Protocol):
    async def add(self, state: MatchState, code: str, events: Sequence[RecordedEvent]) -> None: ...

    async def get(self, match_id: str) -> MatchState | None: ...

    async def get_for_update(self, match_id: str) -> MatchState | None: ...

    async def save(self, state: MatchState, events: Sequence[RecordedEvent]) -> None: ...

    async def code_exists(self, code: str) -> bool: ...

    async def id_by_code(self, code: str) -> str | None: ...

    async def code_of(self, match_id: str) -> str: ...

    async def events_since(self, match_id: str, version: int) -> list[RecordedEvent]: ...

    async def live_match_ids(self) -> list[str]:
        """Matches still in the lobby or in progress."""
        ...


class PlayerRepository(Protocol):
    async def add(self, player_id: str, match_id: str, token_hash: str, now: float) -> None: ...

    async def by_token_hash(self, token_hash: str) -> PlayerRecord | None: ...

    async def list_for_match(self, match_id: str) -> list[PlayerRecord]: ...

    async def touch(self, player_id: str, now: float) -> None: ...

    async def set_client_seq(self, player_id: str, seq: int) -> None: ...

    async def remove(self, player_id: str) -> None: ...


class NotebookRepository(Protocol):
    async def get(self, player_id: str) -> dict[str, Any] | None: ...

    async def save(self, player_id: str, data: dict[str, Any], now: float) -> None: ...


class UnitOfWork(Protocol):
    @property
    def matches(self) -> MatchRepository: ...

    @property
    def players(self) -> PlayerRepository: ...

    @property
    def notebooks(self) -> NotebookRepository: ...

    async def commit(self) -> None: ...

    async def rollback(self) -> None: ...


class UnitOfWorkFactory(Protocol):
    """Opens a fresh unit of work outside a request (realtime push, scheduler, bots)."""

    def __call__(self) -> AbstractAsyncContextManager[UnitOfWork]: ...


# -- realtime ----------------------------------------------------------------
ALL_MATCHES = "*"


class ChangeKind(StrEnum):
    STATE = "state"  # the match advanced (new version)
    PRESENCE = "presence"  # someone (dis)connected; version unchanged


ChangeListener = Callable[[str, ChangeKind], Awaitable[None]]


class Notifier(Protocol):
    """Publishes "match changed" signals. Delivery is at-most-once; subscribers resync."""

    async def publish(self, match_id: str, kind: ChangeKind) -> None: ...


class ChangeBus(Notifier, Protocol):
    """A notifier that also delivers signals (possibly from other processes) to listeners.

    ``match_id == ALL_MATCHES`` asks listeners to refresh everything (e.g. the bus
    reconnected and may have missed signals).
    """

    def subscribe(self, listener: ChangeListener) -> None: ...

    async def start(self) -> None: ...

    async def stop(self) -> None: ...
