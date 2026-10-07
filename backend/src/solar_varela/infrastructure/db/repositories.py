"""SQLAlchemy implementations of the application ports."""

from __future__ import annotations

import hashlib
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from typing import Any

import structlog
from sqlalchemy import delete, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from solar_varela.application.ports import (
    MAX_EVENTS_PER_READ,
    AccountRecord,
    AccountSessionRecord,
    AccountTokenRecord,
    ChangeKind,
    Notifier,
    PlayerRecord,
)
from solar_varela.application.report.builder import build_report
from solar_varela.domain.events import Event, RecordedEvent
from solar_varela.domain.state import MatchPhase, MatchState
from solar_varela.infrastructure.db.models import (
    AccountMetricsRow,
    AccountRow,
    AccountSessionRow,
    AccountTokenRow,
    MatchEventRow,
    MatchParticipantResultRow,
    MatchResultRow,
    MatchRow,
    NotebookRow,
    PlayerRow,
)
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
        if state.phase is MatchPhase.FINALIZADA:
            # Same database transaction as the state transition. The unique round key
            # makes retries and concurrent timeout/bot paths harmless.
            await SqlResultRepository(self._session).record_finished(state)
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

    async def add(
        self,
        player_id: str,
        match_id: str,
        token_hash: str,
        now: float,
        account_id: str | None = None,
    ) -> None:
        self._session.add(
            PlayerRow(
                id=player_id,
                match_id=match_id,
                token_hash=token_hash,
                account_id=account_id,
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

    async def account_in_match(self, account_id: str, match_id: str) -> bool:
        result = await self._session.execute(
            select(PlayerRow.id).where(
                PlayerRow.account_id == account_id, PlayerRow.match_id == match_id
            )
        )
        return result.scalar_one_or_none() is not None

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
        account_id=row.account_id,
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


def _account(row: AccountRow) -> AccountRecord:
    return AccountRecord(
        account_id=row.id,
        email=row.email,
        username=row.username,
        password_hash=row.password_hash,
        email_verified_at=row.email_verified_at,
        disabled=row.disabled,
    )


class SqlAccountRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(
        self, account_id: str, email: str, username: str, password_hash: str, now: float
    ) -> AccountRecord:
        row = AccountRow(
            id=account_id,
            email=email,
            username=username,
            username_key=username.casefold(),
            password_hash=password_hash,
            created_at=now,
            updated_at=now,
        )
        self._session.add(row)
        await self._session.flush()
        self._session.add(AccountMetricsRow(account_id=account_id, updated_at=now))
        await self._session.flush()
        return _account(row)

    async def by_id(self, account_id: str) -> AccountRecord | None:
        row = await self._session.get(AccountRow, account_id)
        return _account(row) if row else None

    async def by_email(self, email: str) -> AccountRecord | None:
        result = await self._session.execute(select(AccountRow).where(AccountRow.email == email))
        row = result.scalar_one_or_none()
        return _account(row) if row else None

    async def username_exists(self, username_key: str, *, except_id: str | None = None) -> bool:
        query = select(AccountRow.id).where(AccountRow.username_key == username_key)
        if except_id is not None:
            query = query.where(AccountRow.id != except_id)
        return (await self._session.execute(query)).scalar_one_or_none() is not None

    async def rename(self, account_id: str, username: str, now: float) -> AccountRecord:
        row = await self._session.get(AccountRow, account_id)
        if row is None:
            raise RuntimeError("account disappeared during rename")
        row.username = username
        row.username_key = username.casefold()
        row.updated_at = now
        await self._session.flush()
        return _account(row)

    async def verify_email(self, account_id: str, now: float) -> None:
        await self._session.execute(
            update(AccountRow)
            .where(AccountRow.id == account_id, AccountRow.email_verified_at.is_(None))
            .values(email_verified_at=now, updated_at=now)
        )

    async def set_password(self, account_id: str, password_hash: str, now: float) -> None:
        await self._session.execute(
            update(AccountRow)
            .where(AccountRow.id == account_id)
            .values(password_hash=password_hash, updated_at=now)
        )


class SqlAccountSessionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(
        self,
        session_id: str,
        account_id: str,
        access_hash: str,
        refresh_hash: str,
        now: float,
        access_expires_at: float,
        refresh_expires_at: float,
    ) -> None:
        self._session.add(
            AccountSessionRow(
                id=session_id,
                account_id=account_id,
                access_token_hash=access_hash,
                refresh_token_hash=refresh_hash,
                access_expires_at=access_expires_at,
                refresh_expires_at=refresh_expires_at,
                created_at=now,
                last_used_at=now,
            )
        )
        await self._session.flush()

    async def by_access_hash(self, token_hash: str) -> AccountSessionRecord | None:
        result = await self._session.execute(
            select(AccountSessionRow).where(AccountSessionRow.access_token_hash == token_hash)
        )
        row = result.scalar_one_or_none()
        return _session_record(row) if row else None

    async def by_refresh_hash(self, token_hash: str) -> AccountSessionRecord | None:
        result = await self._session.execute(
            select(AccountSessionRow)
            .where(
                or_(
                    AccountSessionRow.refresh_token_hash == token_hash,
                    AccountSessionRow.previous_refresh_token_hash == token_hash,
                )
            )
            .with_for_update()
        )
        row = result.scalar_one_or_none()
        return (
            _session_record(row, reused=row.previous_refresh_token_hash == token_hash)
            if row
            else None
        )

    async def rotate(
        self,
        session_id: str,
        access_hash: str,
        refresh_hash: str,
        now: float,
        access_expires_at: float,
        refresh_expires_at: float,
    ) -> None:
        current = await self._session.get(AccountSessionRow, session_id)
        if current is None:
            return
        await self._session.execute(
            update(AccountSessionRow)
            .where(AccountSessionRow.id == session_id, AccountSessionRow.revoked_at.is_(None))
            .values(
                access_token_hash=access_hash,
                previous_refresh_token_hash=current.refresh_token_hash,
                refresh_token_hash=refresh_hash,
                access_expires_at=access_expires_at,
                refresh_expires_at=refresh_expires_at,
                last_used_at=now,
            )
        )

    async def revoke(self, session_id: str, now: float) -> None:
        await self._session.execute(
            update(AccountSessionRow)
            .where(AccountSessionRow.id == session_id, AccountSessionRow.revoked_at.is_(None))
            .values(revoked_at=now)
        )

    async def revoke_all(self, account_id: str, now: float) -> None:
        await self._session.execute(
            update(AccountSessionRow)
            .where(
                AccountSessionRow.account_id == account_id,
                AccountSessionRow.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )


def _session_record(row: AccountSessionRow, *, reused: bool = False) -> AccountSessionRecord:
    return AccountSessionRecord(
        session_id=row.id,
        account_id=row.account_id,
        access_expires_at=row.access_expires_at,
        refresh_expires_at=row.refresh_expires_at,
        revoked_at=row.revoked_at,
        refresh_reused=reused,
    )


class SqlAccountTokenRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def replace(
        self, account_id: str, purpose: str, token_hash: str, now: float, expires_at: float
    ) -> None:
        await self._session.execute(
            delete(AccountTokenRow).where(
                AccountTokenRow.account_id == account_id, AccountTokenRow.purpose == purpose
            )
        )
        self._session.add(
            AccountTokenRow(
                token_hash=token_hash,
                account_id=account_id,
                purpose=purpose,
                expires_at=expires_at,
                created_at=now,
            )
        )
        await self._session.flush()

    async def consume(
        self, token_hash: str, purpose: str, now: float
    ) -> AccountTokenRecord | None:
        result = await self._session.execute(
            delete(AccountTokenRow)
            .where(
                AccountTokenRow.token_hash == token_hash,
                AccountTokenRow.purpose == purpose,
                AccountTokenRow.expires_at > now,
            )
            .returning(
                AccountTokenRow.account_id, AccountTokenRow.purpose, AccountTokenRow.expires_at
            )
        )
        row = result.one_or_none()
        return AccountTokenRecord(row.account_id, row.purpose, row.expires_at) if row else None


class SqlResultRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def record_finished(self, state: MatchState) -> bool:
        if state.phase is not MatchPhase.FINALIZADA:
            return False
        await self._session.flush()
        rows = (
            await self._session.execute(
                select(MatchEventRow)
                .where(
                    MatchEventRow.match_id == state.match_id,
                    MatchEventRow.version > state.round_start_version,
                )
                .order_by(MatchEventRow.version)
            )
        ).scalars()
        records = [
            RecordedEvent(row.version, row.at, Event.from_payload(row.type, row.payload))
            for row in rows
        ]
        report = build_report(state, records)
        finished_at = records[-1].at if records else state.created_at
        result_id = hashlib.sha256(
            f"{state.match_id}:{state.round_start_version}".encode()
        ).hexdigest()[:32]
        created = (
            await self._session.execute(
                insert(MatchResultRow)
                .values(
                    id=result_id,
                    match_id=state.match_id,
                    round_start_version=state.round_start_version,
                    mode=report.mode,
                    ranked=False,
                    winner_player_id=report.winner_id,
                    reason=report.reason,
                    started_at=finished_at - report.summary.duration_seconds,
                    finished_at=finished_at,
                    duration_seconds=report.summary.duration_seconds,
                    summary=to_jsonable(report.summary.model_dump()),
                    schema_version=1,
                )
                .on_conflict_do_nothing(constraint="uq_match_results_round")
                .returning(MatchResultRow.id)
            )
        ).scalar_one_or_none()
        if created is None:
            return False
        linked = {
            row.id: row.account_id
            for row in (
                await self._session.execute(
                    select(PlayerRow).where(PlayerRow.match_id == state.match_id)
                )
            ).scalars()
        }
        for player in report.players:
            metrics = player.model_dump(exclude={"hand", "abilities"})
            account_id = linked.get(player.player_id)
            self._session.add(
                MatchParticipantResultRow(
                    result_id=result_id,
                    player_id=player.player_id,
                    account_id=account_id,
                    username=player.name,
                    suspect_id=player.suspect_id,
                    winner=player.winner,
                    bot_took_over=player.bot_took_over,
                    finished_at=finished_at,
                    metrics=to_jsonable(metrics),
                )
            )
            if account_id is not None:
                await self._increment_metrics(
                    account_id, metrics, report.summary.duration_seconds, finished_at
                )
        await self._session.flush()
        return True

    async def reconcile(self) -> int:
        rows = (
            await self._session.execute(
                select(MatchRow).where(MatchRow.phase == MatchPhase.FINALIZADA.value)
            )
        ).scalars()
        count = 0
        for row in rows:
            count += int(await self.record_finished(MatchState.from_dict(row.state)))
        return count

    async def _increment_metrics(
        self, account_id: str, metrics: dict[str, Any], duration: float, now: float
    ) -> None:
        values = {
            "account_id": account_id,
            "matches": 1,
            "wins": int(bool(metrics["winner"])),
            "turns": int(metrics["turns"]),
            "suggestions": int(metrics["suggestions"]),
            "unrefuted": int(metrics["unrefuted"]),
            "cards_received": int(metrics["cards_received"]),
            "cards_shown": int(metrics["cards_shown"]),
            "squares_walked": int(metrics["squares_walked"]),
            "timeouts": int(metrics["timeouts"]),
            "accusations_right": int(metrics["accusation"] == "certa"),
            "accusations_wrong": int(metrics["accusation"] == "errada"),
            "duration_seconds": duration,
            "updated_at": now,
        }
        statement = insert(AccountMetricsRow).values(**values)
        additive = {
            key: getattr(AccountMetricsRow, key) + getattr(statement.excluded, key)
            for key in values
            if key not in {"account_id", "updated_at"}
        }
        await self._session.execute(
            statement.on_conflict_do_update(
                index_elements=[AccountMetricsRow.account_id],
                set_={**additive, "updated_at": now},
            )
        )

    async def history(
        self, account_id: str, *, before: float | None, limit: int
    ) -> list[dict[str, Any]]:
        query = (
            select(MatchParticipantResultRow, MatchResultRow)
            .join(MatchResultRow, MatchResultRow.id == MatchParticipantResultRow.result_id)
            .where(MatchParticipantResultRow.account_id == account_id)
            .order_by(MatchParticipantResultRow.finished_at.desc())
            .limit(limit)
        )
        if before is not None:
            query = query.where(MatchParticipantResultRow.finished_at < before)
        rows = (await self._session.execute(query)).all()
        return [
            {
                "result_id": result.id,
                "match_id": result.match_id,
                "mode": result.mode,
                "ranked": result.ranked,
                "finished_at": result.finished_at,
                "duration_seconds": result.duration_seconds,
                "reason": result.reason,
                "username": participant.username,
                "suspect_id": participant.suspect_id,
                "winner": participant.winner,
                "bot_took_over": participant.bot_took_over,
                "metrics": participant.metrics,
            }
            for participant, result in rows
        ]

    async def metrics(self, account_id: str) -> dict[str, Any]:
        row = await self._session.get(AccountMetricsRow, account_id)
        if row is None:
            return {"matches": 0, "wins": 0}
        return {
            "matches": row.matches,
            "wins": row.wins,
            "win_rate": round(row.wins / row.matches, 4) if row.matches else 0.0,
            "turns": row.turns,
            "suggestions": row.suggestions,
            "unrefuted": row.unrefuted,
            "cards_received": row.cards_received,
            "cards_shown": row.cards_shown,
            "squares_walked": row.squares_walked,
            "timeouts": row.timeouts,
            "accusations_right": row.accusations_right,
            "accusations_wrong": row.accusations_wrong,
            "duration_seconds": row.duration_seconds,
            "avg_duration_seconds": round(row.duration_seconds / row.matches, 1)
            if row.matches
            else 0.0,
            "avg_turns": round(row.turns / row.matches, 1) if row.matches else 0.0,
        }


class SqlUnitOfWork:
    def __init__(self, session: AsyncSession, notifier: Notifier | None = None) -> None:
        self._session = session
        self._notifier = notifier
        self._changed: set[str] = set()
        self.matches = SqlMatchRepository(session, self._changed)
        self.players = SqlPlayerRepository(session)
        self.notebooks = SqlNotebookRepository(session)
        self.accounts = SqlAccountRepository(session)
        self.account_sessions = SqlAccountSessionRepository(session)
        self.account_tokens = SqlAccountTokenRepository(session)
        self.results = SqlResultRepository(session)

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
