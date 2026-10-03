"""Change-bus adapters: in-process (single worker / tests) and Postgres LISTEN/NOTIFY."""

from __future__ import annotations

import asyncio
import contextlib

import asyncpg  # type: ignore[import-untyped]
import orjson
import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from solar_varela.application.ports import ALL_MATCHES, ChangeKind, ChangeListener

log = structlog.get_logger(__name__)

CHANNEL = "sv_match"
MAX_QUEUE = 10_000
RECONNECT_MIN_SECONDS = 0.5
RECONNECT_MAX_SECONDS = 15.0


class _Dispatcher:
    """Delivers signals to listeners from one worker task, in arrival order."""

    def __init__(self) -> None:
        self._listeners: list[ChangeListener] = []
        self._queue: asyncio.Queue[tuple[str, ChangeKind]] = asyncio.Queue(MAX_QUEUE)
        self._worker: asyncio.Task[None] | None = None

    def subscribe(self, listener: ChangeListener) -> None:
        self._listeners.append(listener)

    def _enqueue(self, match_id: str, kind: ChangeKind) -> None:
        try:
            self._queue.put_nowait((match_id, kind))
        except asyncio.QueueFull:
            log.warning("change_bus_overflow", match_id=match_id)

    async def _start_dispatch(self) -> None:
        if self._worker is None:
            self._worker = asyncio.create_task(self._run(), name="change-bus")

    async def _stop_dispatch(self) -> None:
        if self._worker is not None:
            self._worker.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._worker
            self._worker = None

    async def _run(self) -> None:
        while True:
            match_id, kind = await self._queue.get()
            try:
                for listener in list(self._listeners):
                    try:
                        await listener(match_id, kind)
                    except Exception:
                        log.exception("change_listener_failed", match_id=match_id)
            finally:
                self._queue.task_done()

    async def drain(self) -> None:
        """Wait until every queued signal was handled (tests)."""
        await self._queue.join()


class InMemoryChangeBus(_Dispatcher):
    """Signals stay inside this process. Fine for one worker; used by tests."""

    async def publish(self, match_id: str, kind: ChangeKind) -> None:
        self._enqueue(match_id, kind)

    async def start(self) -> None:
        await self._start_dispatch()

    async def stop(self) -> None:
        await self._stop_dispatch()


class PostgresChangeBus(_Dispatcher):
    """LISTEN/NOTIFY fan-out, so every API worker sees changes made by the others.

    Publishing reuses the SQLAlchemy pool; listening holds one dedicated asyncpg
    connection that is re-opened with backoff when it drops. After a reconnect every
    listener gets an ``ALL_MATCHES`` signal, because notifications may have been lost.
    """

    def __init__(self, engine: AsyncEngine, dsn: str) -> None:
        super().__init__()
        self._engine = engine
        self._dsn = dsn
        self._supervisor: asyncio.Task[None] | None = None

    async def publish(self, match_id: str, kind: ChangeKind) -> None:
        payload = orjson.dumps({"m": match_id, "k": kind.value}).decode()
        async with self._engine.connect() as conn:
            await conn.execute(
                text("SELECT pg_notify(:channel, :payload)"),
                {
                    "channel": CHANNEL,
                    "payload": payload,
                },
            )
            await conn.commit()

    async def start(self) -> None:
        await self._start_dispatch()
        self._supervisor = asyncio.create_task(self._listen_forever(), name="change-bus-listen")

    async def stop(self) -> None:
        if self._supervisor is not None:
            self._supervisor.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._supervisor
            self._supervisor = None
        await self._stop_dispatch()

    async def _listen_forever(self) -> None:
        delay = RECONNECT_MIN_SECONDS
        first = True
        while True:
            conn: asyncpg.Connection | None = None
            try:
                conn = await asyncpg.connect(self._dsn)
                lost = asyncio.Event()
                conn.add_termination_listener(lambda _c, ev=lost: ev.set())
                await conn.add_listener(CHANNEL, self._on_notify)
                if not first:
                    self._enqueue(ALL_MATCHES, ChangeKind.PRESENCE)
                first, delay = False, RECONNECT_MIN_SECONDS
                log.info("change_bus_listening")
                await lost.wait()
                log.warning("change_bus_connection_lost")
            except asyncio.CancelledError:
                if conn is not None and not conn.is_closed():
                    await conn.close()
                raise
            except Exception:
                log.warning("change_bus_connect_failed", retry_in=delay, exc_info=True)
            await asyncio.sleep(delay)
            delay = min(delay * 2, RECONNECT_MAX_SECONDS)

    def _on_notify(self, _conn: object, _pid: int, _channel: str, payload: str) -> None:
        try:
            data = orjson.loads(payload)
            self._enqueue(str(data["m"]), ChangeKind(data["k"]))
        except (orjson.JSONDecodeError, KeyError, ValueError):
            log.warning("change_bus_bad_payload")


def asyncpg_dsn(sqlalchemy_url: str) -> str:
    """``postgresql+asyncpg://…`` → ``postgresql://…`` for a raw asyncpg connection."""
    return sqlalchemy_url.replace("postgresql+asyncpg://", "postgresql://", 1)
