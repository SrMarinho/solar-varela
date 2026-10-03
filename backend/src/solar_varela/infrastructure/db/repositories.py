"""SQLAlchemy implementations of the application ports."""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from typing import Any

import structlog
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from solar_varela.application.ports import (
    MAX_EVENTS_PER_READ,
    ChangeKind,
    Notifier,
    PlayerRecord,
)
from solar_varela.domain.events import Event, RecordedEvent
from solar_varela.domain.state import MatchPhase, MatchState
from solar_varela.infrastructure.db.models import MatchEventRow, MatchRow, NotebookRow, PlayerRow
from solar_varela.infrastructure.json import to_jsonable

LIVE_PHASES = (MatchPhase.LOBBY.value, MatchPhase.EM_ANDAMENTO.value)

log = structlog.get_logger(__name__)


class SqlMatchRepository:
    def __init__(self, session: AsyncSession, changed: set[str] | None = None) -> None:
        self._session = session
        # Matches written in this unit of work; announced after commit.
        self._changed = changed if changed is not None else set()

    async def add(self, state: MatchState, code: str, events: Sequence[RecordedEvent]) -> None:
        self._session.add(
            MatchRow(
                id=state.match_id,
                code=code,
                phase=state.phase.value,
                version=state.version,
                state=to_jsonable(state.to_dict()),
                created_at=state.created_at,
                updated_at=state.created_at,
            )
        )
        await self._session.flush()
        self._append(state.match_id, events)
        self._changed.add(state.match_id)

    async def get(self, match_id: str) -> MatchState | None:
        row = await self._session.get(MatchRow, match_id)
        return MatchState.from_dict(row.state) if row else None

    async def get_for_update(self, match_id: str) -> MatchState | None:
        result = await self._session.execute(
            select(MatchRow)
            .where(MatchRow.id == match_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        row = result.scalar_one_or_none()
        return MatchState.from_dict(row.state) if row else None

    async def save(self, state: MatchState, events: Sequence[RecordedEvent]) -> None:
        if not events:
            return
        at = events[-1].at
        await self._session.execute(
            update(MatchRow)
            .where(MatchRow.id == state.match_id)
            .values(
                phase=state.phase.value,
                version=state.version,
                state=to_jsonable(state.to_dict()),
                updated_at=at,
            )
        )
        self._append(state.match_id, events)
        self._changed.add(state.match_id)

    def _append(self, match_id: str, events: Sequence[RecordedEvent]) -> None:
        for record in events:
            self._session.add(
                MatchEventRow(
                    match_id=match_id,
                    version=record.version,
                    type=record.event.type,
                    payload=to_jsonable(record.event.payload()),
                    at=record.at,
                )
            )

    async def code_exists(self, code: str) -> bool:
        return await self.id_by_code(code) is not None

    async def id_by_code(self, code: str) -> str | None:
        result = await self._session.execute(select(MatchRow.id).where(MatchRow.code == code))
        return result.scalar_one_or_none()

    async def code_of(self, match_id: str) -> str:
        result = await self._session.execute(select(MatchRow.code).where(MatchRow.id == match_id))
        return result.scalar_one()

    async def events_since(self, match_id: str, version: int) -> list[RecordedEvent]:
        result = await self._session.execute(
            select(MatchEventRow)
            .where(MatchEventRow.match_id == match_id, MatchEventRow.version > version)
            .order_by(MatchEventRow.version)
            .limit(MAX_EVENTS_PER_READ)
        )
        return [
            RecordedEvent(row.version, row.at, Event.from_payload(row.type, row.payload))
            for row in result.scalars()
        ]

    async def live_match_ids(self) -> list[str]:
        result = await self._session.execute(
            select(MatchRow.id).where(MatchRow.phase.in_(LIVE_PHASES))
        )
        return list(result.scalars())


class SqlPlayerRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, player_id: str, match_id: str, token_hash: str, now: float) -> None:
        self._session.add(
            PlayerRow(
                id=player_id,
                match_id=match_id,
                token_hash=token_hash,
                created_at=now,
                last_seen=now,
                last_client_seq=0,
            )
        )
        await self._session.flush()

    async def by_token_hash(self, token_hash: str) -> PlayerRecord | None:
        result = await self._session.execute(
            select(PlayerRow).where(PlayerRow.token_hash == token_hash)
        )
        row = result.scalar_one_or_none()
        return _record(row) if row else None

    async def list_for_match(self, match_id: str) -> list[PlayerRecord]:
        result = await self._session.execute(
            select(PlayerRow).where(PlayerRow.match_id == match_id)
        )
        return [_record(row) for row in result.scalars()]

    async def touch(self, player_id: str, now: float) -> None:
        await self._session.execute(
            update(PlayerRow).where(PlayerRow.id == player_id).values(last_seen=now)
        )

    async def set_client_seq(self, player_id: str, seq: int) -> None:
        await self._session.execute(
            update(PlayerRow).where(PlayerRow.id == player_id).values(last_client_seq=seq)
        )

    async def remove(self, player_id: str) -> None:
        await self._session.execute(delete(PlayerRow).where(PlayerRow.id == player_id))


def _record(row: PlayerRow) -> PlayerRecord:
    return PlayerRecord(
        player_id=row.id,
        match_id=row.match_id,
        last_seen=row.last_seen,
        last_client_seq=row.last_client_seq,
    )


class SqlNotebookRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, player_id: str) -> dict[str, Any] | None:
        row = await self._session.get(NotebookRow, player_id)
        return row.data if row else None

    async def save(self, player_id: str, data: dict[str, Any], now: float) -> None:
        row = await self._session.get(NotebookRow, player_id)
        if row is None:
            self._session.add(NotebookRow(player_id=player_id, data=data, updated_at=now))
        else:
            row.data = data
            row.updated_at = now


class SqlUnitOfWork:
    def __init__(self, session: AsyncSession, notifier: Notifier | None = None) -> None:
        self._session = session
        self._notifier = notifier
        self._changed: set[str] = set()
        self.matches = SqlMatchRepository(session, self._changed)
        self.players = SqlPlayerRepository(session)
        self.notebooks = SqlNotebookRepository(session)

    async def commit(self) -> None:
        await self._session.commit()
        changed = sorted(self._changed)
        self._changed.clear()
        if self._notifier is None:
            return
        for match_id in changed:
            # Only after the commit: listeners must never see uncommitted state.
            try:
                await self._notifier.publish(match_id, ChangeKind.STATE)
            except Exception:
                # Push is best effort; clients still resync by version.
                log.warning("notify_failed", match_id=match_id, exc_info=True)

    async def rollback(self) -> None:
        await self._session.rollback()
        self._changed.clear()


class SqlUnitOfWorkFactory:
    """Opens a session-backed unit of work outside the request scope."""

    def __init__(
        self, sessions: async_sessionmaker[AsyncSession], notifier: Notifier | None = None
    ) -> None:
        self._sessions = sessions
        self._notifier = notifier

    @asynccontextmanager
    async def __call__(self) -> AsyncIterator[SqlUnitOfWork]:
        async with self._sessions() as session:
            yield SqlUnitOfWork(session, self._notifier)
