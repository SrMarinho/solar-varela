"""SQLAlchemy implementations of the application ports."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from solar_varela.application.ports import PlayerRecord
from solar_varela.domain.events import Event, RecordedEvent
from solar_varela.domain.state import MatchState
from solar_varela.infrastructure.db.models import MatchEventRow, MatchRow, NotebookRow, PlayerRow
from solar_varela.infrastructure.json import to_jsonable

MAX_EVENTS_PER_READ = 2000


class SqlMatchRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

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
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self.matches = SqlMatchRepository(session)
        self.players = SqlPlayerRepository(session)
        self.notebooks = SqlNotebookRepository(session)

    async def commit(self) -> None:
        await self._session.commit()

    async def rollback(self) -> None:
        await self._session.rollback()
