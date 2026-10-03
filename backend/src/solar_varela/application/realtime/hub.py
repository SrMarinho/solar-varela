"""Local registry of live subscribers (WebSocket sessions) per match."""

from __future__ import annotations

from typing import Protocol

from solar_varela.application.ports import ALL_MATCHES, ChangeKind


class Subscriber(Protocol):
    @property
    def player_id(self) -> str: ...

    def wake(self, *, force: bool) -> None:
        """Ask the subscriber to push a fresh view; ``force`` even without a new version."""
        ...

    async def close(self, code: int, reason: str) -> None: ...


class HubFull(Exception):
    """The process reached its live connection limit."""


class RealtimeHub:
    """At most one subscriber per player; a newer connection replaces the older one."""

    def __init__(self, max_connections: int) -> None:
        self._max = max_connections
        self._subs: dict[str, dict[str, Subscriber]] = {}

    @property
    def size(self) -> int:
        return sum(len(players) for players in self._subs.values())

    def register(self, match_id: str, subscriber: Subscriber) -> Subscriber | None:
        players = self._subs.get(match_id, {})
        previous = players.get(subscriber.player_id)
        if previous is None and self.size >= self._max:
            raise HubFull()
        self._subs.setdefault(match_id, players)[subscriber.player_id] = subscriber
        return previous

    def unregister(self, match_id: str, subscriber: Subscriber) -> None:
        players = self._subs.get(match_id)
        if players is None or players.get(subscriber.player_id) is not subscriber:
            return
        del players[subscriber.player_id]
        if not players:
            del self._subs[match_id]

    def has_subscribers(self, match_id: str) -> bool:
        return bool(self._subs.get(match_id))

    async def on_change(self, match_id: str, kind: ChangeKind) -> None:
        force = kind is ChangeKind.PRESENCE
        if match_id == ALL_MATCHES:
            targets = [s for players in self._subs.values() for s in players.values()]
        else:
            targets = list(self._subs.get(match_id, {}).values())
        for subscriber in targets:
            subscriber.wake(force=force)

    async def close_all(self, code: int, reason: str) -> None:
        subscribers = [s for players in self._subs.values() for s in players.values()]
        self._subs.clear()
        for subscriber in subscribers:
            await subscriber.close(code, reason)
