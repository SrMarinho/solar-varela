"""WebSocket gateway: pushes the player's view whenever the match changes.

Protocol (JSON text frames)::

    client → {"type": "auth", "token": "...", "since": 0}   first frame, within 5 s
    client → {"type": "ping"}                                 heartbeat (~5 s)
    client → {"type": "resync", "since": 12}                  ask for events after 12
    server → {"type": "update", "data": ViewUpdate}
    server → {"type": "pong", "server_time": 1.0, "version": 12}

The token travels in the first frame, never in the URL, so it does not end up in proxy
or tunnel access logs. Commands still go through ``POST /commands`` (idempotent,
rate limited); this socket is read-only.

Close codes: 4401 unauthorized/left, 4403 origin, 4404 match gone, 4408 auth timeout,
4409 replaced by a newer connection, 4413 frame too large, 4429 flooding,
1013 server full, 1001 server shutting down.
"""

from __future__ import annotations

import asyncio
import contextlib
import time
from typing import Annotated, Any, Literal

import orjson
import structlog
from fastapi import APIRouter, Path, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field, ValidationError
from starlette.websockets import WebSocketState

from solar_varela.application.errors import NotFound, Unauthorized
from solar_varela.application.ports import ChangeKind, Clock, Notifier, TokenService
from solar_varela.application.ports import UnitOfWorkFactory as UowFactory
from solar_varela.application.projection.projector import Projector
from solar_varela.application.realtime.hub import HubFull, RealtimeHub
from solar_varela.application.realtime.supervisor import MatchSupervisor
from solar_varela.application.use_cases.common import (
    TOUCH_INTERVAL_SECONDS,
    Authenticator,
    ViewAssembler,
)
from solar_varela.infrastructure.settings import Settings

log = structlog.get_logger(__name__)

router = APIRouter(prefix="/api/matches", tags=["realtime"])

MAX_FRAME_BYTES = 1024
RATE_PER_SECOND = 10
RATE_BURST = 20

CLOSE_UNAUTHORIZED = 4401
CLOSE_ORIGIN = 4403
CLOSE_NOT_FOUND = 4404
CLOSE_AUTH_TIMEOUT = 4408
CLOSE_REPLACED = 4409
CLOSE_TOO_LARGE = 4413
CLOSE_FLOOD = 4429
CLOSE_TRY_AGAIN = 1013
CLOSE_INTERNAL = 1011

BAD_FRAME = {"type": "error", "code": "BAD_FRAME", "reason": "Mensagem inválida."}


class AuthIn(BaseModel):
    type: Literal["auth"]
    token: str = Field(min_length=1, max_length=128)
    since: int = Field(default=0, ge=0, le=2**31)


class PingIn(BaseModel):
    type: Literal["ping"]


class ResyncIn(BaseModel):
    type: Literal["resync"]
    since: int = Field(ge=0, le=2**31)


class ClientFrame(BaseModel):
    frame: Annotated[PingIn | ResyncIn, Field(discriminator="type")]


class _Closed(Exception):
    def __init__(self, code: int, reason: str) -> None:
        super().__init__(reason)
        self.code = code
        self.reason = reason


class _Deps:
    """App-scoped collaborators, resolved once per connection from the container."""

    def __init__(self, websocket: WebSocket) -> None:
        self.websocket = websocket

    async def load(self) -> _Deps:
        container = self.websocket.app.state.dishka_container
        self.settings: Settings = await container.get(Settings)
        self.uows: UowFactory = await container.get(UowFactory)
        self.tokens: TokenService = await container.get(TokenService)
        self.projector: Projector = await container.get(Projector)
        self.clock: Clock = await container.get(Clock)
        self.notifier: Notifier = await container.get(Notifier)
        self.hub: RealtimeHub = await container.get(RealtimeHub)
        self.supervisor: MatchSupervisor = await container.get(MatchSupervisor)
        return self


class _TokenBucket:
    def __init__(self, rate: float, burst: int) -> None:
        self._rate, self._burst = rate, float(burst)
        self._tokens, self._at = float(burst), time.monotonic()

    def take(self) -> bool:
        now = time.monotonic()
        self._tokens = min(self._burst, self._tokens + (now - self._at) * self._rate)
        self._at = now
        if self._tokens < 1:
            return False
        self._tokens -= 1
        return True


class WebSocketSession:
    """One authenticated socket. Pushes are coalesced: a burst of changes → one view."""

    def __init__(self, deps: _Deps, match_id: str, player_id: str, since: int) -> None:
        self._deps = deps
        self._ws = deps.websocket
        self.match_id = match_id
        self._player_id = player_id
        self.sent_version = since
        self._wake = asyncio.Event()
        self._force = False
        self._send_lock = asyncio.Lock()
        self._last_touch = deps.clock.now()
        self.closed: asyncio.Future[tuple[int, str]] = asyncio.get_running_loop().create_future()

    @property
    def player_id(self) -> str:
        return self._player_id

    def wake(self, *, force: bool) -> None:
        self._force = self._force or force
        self._wake.set()

    async def close(self, code: int, reason: str) -> None:
        if not self.closed.done():
            self.closed.set_result((code, reason))

    async def send(self, message: dict[str, Any]) -> None:
        async with self._send_lock:
            await self._ws.send_text(orjson.dumps(message).decode())

    async def push_loop(self) -> None:
        while True:
            await self._wake.wait()
            self._wake.clear()
            force, self._force = self._force, False
            await self.push(force=force)

    async def push(self, *, force: bool) -> None:
        async with self._deps.uows() as uow:
            state = await uow.matches.get(self.match_id)
            if state is None:
                await self.close(CLOSE_NOT_FOUND, "match gone")
                return
            if not state.has_player(self.player_id):
                await self.close(CLOSE_UNAUTHORIZED, "left the match")
                return
            if state.version <= self.sent_version and not force:
                return
            views = ViewAssembler(uow, self._deps.projector, self._deps.clock)
            update = await views.update(state, self.player_id, self.sent_version)
        self.sent_version = max(self.sent_version, update.view.version)
        await self.send({"type": "update", "data": update.model_dump(mode="json")})

    async def heartbeat(self) -> None:
        now = self._deps.clock.now()
        if now - self._last_touch >= TOUCH_INTERVAL_SECONDS:
            self._last_touch = now
            async with self._deps.uows() as uow:
                await uow.players.touch(self.player_id, now)
                await uow.commit()
        await self.send(
            {"type": "pong", "server_time": now, "version": self.sent_version},
        )


def _origin_allowed(websocket: WebSocket, settings: Settings) -> bool:
    origin = websocket.headers.get("origin")
    # Non-browser clients (Godot, tests) send no Origin; browsers always do.
    return origin is None or origin.rstrip("/") in settings.ws_origins


async def _receive_frame(websocket: WebSocket) -> str:
    message = await websocket.receive_text()
    if len(message.encode()) > MAX_FRAME_BYTES:
        raise _Closed(CLOSE_TOO_LARGE, "frame too large")
    return message


async def _authenticate(deps: _Deps, match_id: str) -> tuple[str, int]:
    try:
        raw = await asyncio.wait_for(_receive_frame(deps.websocket), deps.settings.ws_auth_timeout)
    except TimeoutError as exc:
        raise _Closed(CLOSE_AUTH_TIMEOUT, "auth timeout") from exc
    try:
        auth = AuthIn.model_validate_json(raw)
    except ValidationError as exc:
        raise _Closed(CLOSE_UNAUTHORIZED, "auth expected") from exc
    async with deps.uows() as uow:
        try:
            player = await Authenticator(uow, deps.tokens).player_for(auth.token, match_id)
        except Unauthorized as exc:
            raise _Closed(CLOSE_UNAUTHORIZED, "unauthorized") from exc
        if await uow.matches.get(match_id) is None:
            raise _Closed(CLOSE_NOT_FOUND, "match not found")
        await uow.players.touch(player.player_id, deps.clock.now())
        await uow.commit()
    return player.player_id, auth.since


async def _read_loop(session: WebSocketSession, websocket: WebSocket) -> None:
    bucket = _TokenBucket(RATE_PER_SECOND, RATE_BURST)
    while True:
        raw = await _receive_frame(websocket)
        if not bucket.take():
            raise _Closed(CLOSE_FLOOD, "too many messages")
        try:
            frame = ClientFrame.model_validate({"frame": orjson.loads(raw)}).frame
        except (orjson.JSONDecodeError, ValidationError):
            await session.send(BAD_FRAME)
            continue
        if isinstance(frame, PingIn):
            await session.heartbeat()
        else:
            session.sent_version = min(session.sent_version, frame.since)
            session.wake(force=True)


async def _serve(session: WebSocketSession, websocket: WebSocket) -> None:
    """Run push and read loops until either ends or the session is closed by the hub."""
    tasks: list[asyncio.Future[Any]] = [
        asyncio.create_task(session.push_loop()),
        asyncio.create_task(_read_loop(session, websocket)),
    ]
    try:
        done, _ = await asyncio.wait([*tasks, session.closed], return_when=asyncio.FIRST_COMPLETED)
        if session.closed in done:
            raise _Closed(*session.closed.result())
        for task in done:
            task.result()  # re-raise _Closed / disconnect from the finished loop
    finally:
        for task in tasks:
            task.cancel()
        for task in tasks:
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await task


async def _close(websocket: WebSocket, code: int, reason: str) -> None:
    if websocket.client_state is WebSocketState.CONNECTED:
        with contextlib.suppress(RuntimeError, WebSocketDisconnect):
            await websocket.close(code, reason)


@router.websocket("/{match_id}/ws")
async def match_socket(
    websocket: WebSocket, match_id: Annotated[str, Path(pattern=r"^[0-9a-f]{32}$")]
) -> None:
    deps = await _Deps(websocket).load()
    await websocket.accept()
    if not _origin_allowed(websocket, deps.settings):
        await _close(websocket, CLOSE_ORIGIN, "origin not allowed")
        return

    session: WebSocketSession | None = None
    try:
        player_id, since = await _authenticate(deps, match_id)
        session = WebSocketSession(deps, match_id, player_id, since)
        try:
            previous = deps.hub.register(match_id, session)
        except HubFull as exc:
            session = None
            raise _Closed(CLOSE_TRY_AGAIN, "server full") from exc
        if previous is not None:
            await previous.close(CLOSE_REPLACED, "replaced by a newer connection")
        structlog.contextvars.bind_contextvars(match_id=match_id, player_id=player_id)
        log.info("ws_connected")
        await deps.notifier.publish(match_id, ChangeKind.PRESENCE)
        await session.push(force=True)
        await _serve(session, websocket)
    except _Closed as closing:
        await _close(websocket, closing.code, closing.reason)
    except (WebSocketDisconnect, RuntimeError):
        pass
    except (NotFound, Unauthorized):
        await _close(websocket, CLOSE_UNAUTHORIZED, "unauthorized")
    except Exception:
        log.exception("ws_failed")
        await _close(websocket, CLOSE_INTERNAL, "internal error")
    finally:
        if session is not None:
            deps.hub.unregister(match_id, session)
            log.info("ws_disconnected")
            with contextlib.suppress(Exception):
                await deps.notifier.publish(match_id, ChangeKind.PRESENCE)
            deps.supervisor.presence_changed_later(match_id)
        structlog.contextvars.unbind_contextvars("match_id", "player_id")
