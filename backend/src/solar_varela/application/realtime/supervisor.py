"""Server-side clock for live matches.

Polling clients drive deadlines lazily, but with push transports nobody polls. The
supervisor keeps one timer per live match, armed at ``engine.next_deadline`` and
re-armed after every change. Firing goes through ``TimeoutGuard`` under the row lock,
so several workers (or a concurrent poll) never fire the same deadline twice.
"""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Coroutine
from typing import Any, Protocol

import structlog

from solar_varela.application.errors import NotFound
from solar_varela.application.ports import (
    ALL_MATCHES,
    ChangeKind,
    Clock,
    Notifier,
    UnitOfWorkFactory,
)
from solar_varela.application.projection.projector import CONNECTED_WINDOW_SECONDS
from solar_varela.application.use_cases.common import TimeoutGuard
from solar_varela.domain.catalog import RECONNECT_GRACE_SECONDS
from solar_varela.domain.engine import GameEngine
from solar_varela.domain.state import MatchPhase, MatchState

log = structlog.get_logger(__name__)

FIRE_SLACK_SECONDS = 0.05
# After a disconnect, re-announce presence when the derived status changes.
PRESENCE_RECHECKS = (CONNECTED_WINDOW_SECONDS + 1, RECONNECT_GRACE_SECONDS + 1)
LIVE_PHASES = (MatchPhase.LOBBY, MatchPhase.EM_ANDAMENTO)


class MatchHook(Protocol):
    """Extra per-match behaviour run with the latest committed state (e.g. bots)."""

    async def after_refresh(self, state: MatchState) -> None: ...

    async def after_finish(self, state: MatchState) -> None: ...

    def forget(self, match_id: str) -> None: ...


class MatchSupervisor:
    def __init__(
        self,
        uows: UnitOfWorkFactory,
        engine: GameEngine,
        clock: Clock,
        notifier: Notifier,
    ) -> None:
        self._uows = uows
        self._engine = engine
        self._clock = clock
        self._notifier = notifier
        self._timers: dict[str, asyncio.TimerHandle] = {}
        self._later: set[asyncio.TimerHandle] = set()
        self._tasks: set[asyncio.Task[Any]] = set()
        self._hooks: list[MatchHook] = []

    def add_hook(self, hook: MatchHook) -> None:
        self._hooks.append(hook)

    # -- lifecycle ------------------------------------------------------------
    async def start(self) -> None:
        async with self._uows() as uow:
            match_ids = await uow.matches.live_match_ids()
        for match_id in match_ids:
            self.spawn(self.refresh(match_id))

    async def stop(self) -> None:
        for handle in [*self._timers.values(), *self._later]:
            handle.cancel()
        self._timers.clear()
        self._later.clear()
        tasks = list(self._tasks)
        for task in tasks:
            task.cancel()
        for task in tasks:
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await task

    # -- change bus listener ----------------------------------------------------
    async def on_change(self, match_id: str, kind: ChangeKind) -> None:
        if match_id == ALL_MATCHES:
            async with self._uows() as uow:
                ids = set(await uow.matches.live_match_ids()) | set(self._timers)
            for each in ids:
                self.spawn(self.refresh(each))
        elif kind is ChangeKind.STATE:
            self.spawn(self.refresh(match_id))

    def presence_changed_later(self, match_id: str) -> None:
        """Re-broadcast presence when a dropped player turns "reconectando"/"desconectado"."""
        for delay in PRESENCE_RECHECKS:
            self.call_later(delay, lambda: self._presence(match_id))

    async def _presence(self, match_id: str) -> None:
        await self._notifier.publish(match_id, ChangeKind.PRESENCE)
        await self.refresh(match_id)

    # -- timers -------------------------------------------------------------------
    async def refresh(self, match_id: str) -> None:
        async with self._uows() as uow:
            state = await uow.matches.get(match_id)
        if state is None or state.phase not in LIVE_PHASES:
            if state is not None and state.phase is MatchPhase.FINALIZADA:
                for hook in self._hooks:
                    await hook.after_finish(state)
            self.forget(match_id)
            return
        self._arm(match_id, self._engine.next_deadline(state))
        for hook in self._hooks:
            await hook.after_refresh(state)

    def _arm(self, match_id: str, deadline: float | None) -> None:
        self._disarm(match_id)
        if deadline is None:
            return
        delay = max(0.0, deadline - self._clock.now()) + FIRE_SLACK_SECONDS
        self._timers[match_id] = asyncio.get_running_loop().call_later(
            delay, lambda: self.spawn(self._fire(match_id))
        )

    def forget(self, match_id: str) -> None:
        self._disarm(match_id)
        for hook in self._hooks:
            hook.forget(match_id)

    def _disarm(self, match_id: str) -> None:
        handle = self._timers.pop(match_id, None)
        if handle is not None:
            handle.cancel()

    async def _fire(self, match_id: str) -> None:
        self._timers.pop(match_id, None)
        try:
            async with self._uows() as uow:
                await TimeoutGuard(uow, self._engine).load_fresh(match_id, self._clock.now())
        except NotFound:
            self.forget(match_id)
            return
        # A commit publishes a change that re-arms; re-arm anyway in case nothing was due.
        await self.refresh(match_id)

    # -- task helpers ---------------------------------------------------------------
    def call_later(self, delay: float, factory: Any) -> None:
        """Run ``factory()`` (a coroutine factory) after ``delay`` seconds."""
        holder: list[asyncio.TimerHandle] = []

        def fire() -> None:
            self._later.discard(holder[0])
            self.spawn(factory())

        holder.append(asyncio.get_running_loop().call_later(delay, fire))
        self._later.add(holder[0])

    def spawn(self, coro: Coroutine[Any, Any, Any]) -> None:
        task = asyncio.create_task(coro)
        self._tasks.add(task)
        task.add_done_callback(self._task_done)

    def _task_done(self, task: asyncio.Task[Any]) -> None:
        self._tasks.discard(task)
        if not task.cancelled() and (error := task.exception()) is not None:
            log.error("supervisor_task_failed", exc_info=error)
