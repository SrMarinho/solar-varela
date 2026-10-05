"""Archives every match played on the server once it ends, in the same format as the
simulator, so live matches feed the balance report too."""

from __future__ import annotations

import asyncio
from pathlib import Path

import structlog

from solar_varela.application.analysis import archive
from solar_varela.application.ports import MAX_EVENTS_PER_READ, UnitOfWorkFactory
from solar_varela.domain.events import RecordedEvent
from solar_varela.domain.state import MatchState

log = structlog.get_logger(__name__)


class MatchArchiver:
    """A ``MatchHook``: writes ``<dir>/<match_id>[-r<round>].json`` once per round."""

    def __init__(self, uows: UnitOfWorkFactory, directory: Path | None) -> None:
        self._uows = uows
        self._dir = directory
        self._done: set[str] = set()

    @staticmethod
    def record_id(state: MatchState) -> str:
        """A room can be played again ("jogar de novo"): each round gets its own file."""
        rnd = state.round_start_version
        return state.match_id if rnd == 0 else f"{state.match_id}-r{rnd}"

    async def after_refresh(self, state: MatchState) -> None:
        return None

    async def after_finish(self, state: MatchState) -> None:
        if self._dir is None:
            return
        record_id = self.record_id(state)
        if record_id in self._done or (self._dir / f"{record_id}.json").exists():
            self._done.add(record_id)
            return
        self._done.add(record_id)
        records = await self._events(state)
        record = archive.match_record(state, records, source="live", batch="live")
        record["match_id"] = record_id
        await asyncio.to_thread(archive.write, self._dir, record)
        log.info("match_archived", match_id=state.match_id, file=record_id)

    def forget(self, match_id: str) -> None:
        return None

    async def _events(self, state: MatchState) -> list[RecordedEvent]:
        records: list[RecordedEvent] = []
        since = state.round_start_version
        async with self._uows() as uow:
            while True:
                chunk = await uow.matches.events_since(state.match_id, since)
                records.extend(chunk)
                if len(chunk) < MAX_EVENTS_PER_READ:
                    return records
                since = chunk[-1].version
