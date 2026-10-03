from __future__ import annotations

import time
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Any

import httpx
import pytest
from httpx_ws import AsyncWebSocketSession, WebSocketDisconnect, aconnect_ws
from httpx_ws.transport import ASGIWebSocketTransport
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from solar_varela.application.ports import ChangeKind, Notifier
from tests.api.test_match_flow import Player, by_id, create, join, started_match

RECEIVE_TIMEOUT = 5.0


@asynccontextmanager
async def ws_client(app: Any) -> AsyncIterator[httpx.AsyncClient]:
    # Opened inside each test: anyio needs the transport entered and exited in one task.
    transport = ASGIWebSocketTransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
        yield http


@asynccontextmanager
async def socket(
    http: httpx.AsyncClient, player: Player, since: int = 0, **headers: str
) -> AsyncIterator[AsyncWebSocketSession]:
    async with aconnect_ws(f"/api/matches/{player.match_id}/ws", http, headers=headers) as ws:
        await ws.send_json({"type": "auth", "token": player.token, "since": since})
        yield ws


async def next_update(ws: AsyncWebSocketSession) -> dict[str, Any]:
    while True:
        message = await ws.receive_json(timeout=RECEIVE_TIMEOUT)
        if message["type"] == "update":
            data: dict[str, Any] = message["data"]
            return data


async def update_until(
    ws: AsyncWebSocketSession, predicate: Callable[[dict[str, Any]], bool]
) -> dict[str, Any]:
    for _ in range(10):
        data = await next_update(ws)
        if predicate(data):
            return data
    raise AssertionError("expected update never arrived")


async def close_code(ws: AsyncWebSocketSession) -> int:
    with pytest.raises(WebSocketDisconnect) as info:
        for _ in range(10):
            await ws.receive_text(timeout=RECEIVE_TIMEOUT)
    return info.value.code


class TestHandshake:
    async def test_first_frame_is_the_current_view(self, app: Any) -> None:
        async with ws_client(app) as http:
            host = await create(http)
            async with socket(http, host) as ws:
                data = await next_update(ws)
        assert data["view"]["me"]["player_id"] == host.player_id
        assert data["events"]

    async def test_wrong_token_is_closed(self, app: Any) -> None:
        async with ws_client(app) as http:
            host = await create(http)
            other = await create(http, "B")
            async with aconnect_ws(f"/api/matches/{host.match_id}/ws", http) as ws:
                await ws.send_json({"type": "auth", "token": other.token, "since": 0})
                assert await close_code(ws) == 4401

    async def test_missing_auth_times_out(self, app: Any) -> None:
        async with ws_client(app) as http:
            host = await create(http)
            async with aconnect_ws(f"/api/matches/{host.match_id}/ws", http) as ws:
                assert await close_code(ws) == 4408

    async def test_foreign_origin_is_rejected(self, app: Any) -> None:
        async with ws_client(app) as http:
            host = await create(http)
            async with socket(http, host, origin="https://evil.example") as ws:
                assert await close_code(ws) == 4403

    async def test_newer_connection_replaces_older(self, app: Any) -> None:
        async with ws_client(app) as http:
            host = await create(http)
            async with socket(http, host) as first:
                await next_update(first)
                async with socket(http, host) as second:
                    await next_update(second)
                    assert await close_code(first) == 4409

    async def test_ping_gets_pong(self, app: Any) -> None:
        async with ws_client(app) as http:
            host = await create(http)
            async with socket(http, host) as ws:
                data = await next_update(ws)
                await ws.send_json({"type": "ping"})
                message = await ws.receive_json(timeout=RECEIVE_TIMEOUT)
                while message["type"] != "pong":
                    message = await ws.receive_json(timeout=RECEIVE_TIMEOUT)
        assert message["version"] == data["view"]["version"]

    async def test_bad_frame_is_reported_not_fatal(self, app: Any) -> None:
        async with ws_client(app) as http:
            host = await create(http)
            async with socket(http, host) as ws:
                await next_update(ws)
                await ws.send_text("{nope")
                assert (await ws.receive_json(timeout=RECEIVE_TIMEOUT))["code"] == "BAD_FRAME"
                await ws.send_json({"type": "ping"})
                assert (await ws.receive_json(timeout=RECEIVE_TIMEOUT))["type"] == "pong"

    async def test_oversized_frame_closes(self, app: Any) -> None:
        async with ws_client(app) as http:
            host = await create(http)
            async with socket(http, host) as ws:
                await next_update(ws)
                await ws.send_text("x" * 5000)
                assert await close_code(ws) == 4413


class TestPush:
    async def test_lobby_join_is_pushed(self, app: Any) -> None:
        async with ws_client(app) as http:
            host = await create(http)
            async with socket(http, host) as ws:
                await next_update(ws)
                await join(http, host.code, "Bia")
                data = await update_until(ws, lambda d: len(d["view"]["players"]) == 2)
        assert "PlayerJoined" in {e["type"] for e in data["events"]}

    async def test_other_players_command_is_pushed(self, app: Any) -> None:
        async with ws_client(app) as http:
            players = await started_match(http, 3)
            active = by_id(players, players[0].view["turn"]["active_player_id"])
            watcher = next(p for p in players if p is not active)
            async with socket(http, watcher, since=watcher.version) as ws:
                first = await next_update(ws)
                await active.ok({"type": "RollDice"})
                data = await update_until(
                    ws, lambda d: d["view"]["version"] > first["view"]["version"]
                )
        assert data["view"]["turn"]["dice"] is not None
        # Same projection as polling: other players' hands never leak.
        assert all(e["type"] != "HandDealt" for e in data["events"])

    async def test_resync_replays_events(self, app: Any) -> None:
        async with ws_client(app) as http:
            host = await create(http)
            async with socket(http, host, since=0) as ws:
                first = await next_update(ws)
                await ws.send_json({"type": "resync", "since": 0})
                again = await next_update(ws)
        assert [e["version"] for e in again["events"]] == [e["version"] for e in first["events"]]

    async def test_presence_is_pushed(self, app: Any) -> None:
        async with ws_client(app) as http:
            host = await create(http)
            guest = await join(http, host.code, "Bia")
            async with socket(http, host) as ws:
                await next_update(ws)
                async with socket(http, guest) as other:
                    await next_update(other)
                    # Woken by the guest's presence even without a new version.
                    await next_update(ws)

    async def test_left_player_socket_is_closed(self, app: Any) -> None:
        async with ws_client(app) as http:
            host = await create(http)
            guest = await join(http, host.code, "Bia")
            async with socket(http, guest) as ws:
                await next_update(ws)
                assert (await guest.send({"type": "LeaveMatch"})).status_code == 204
                assert await close_code(ws) == 4401


class TestServerClock:
    async def test_turn_deadline_fires_without_polling(self, app: Any, database_url: str) -> None:
        async with ws_client(app) as http:
            players = await started_match(http, 3)
            match_id = players[0].match_id
            active_id = players[0].view["turn"]["active_player_id"]
            turn_number = players[0].view["turn"]["number"]
            engine = create_async_engine(database_url)
            async with engine.begin() as conn:
                await conn.execute(
                    text(
                        "UPDATE matches SET state = jsonb_set(state, '{turn,deadline}', "
                        "to_jsonb(CAST(:deadline AS double precision))) WHERE id = :id"
                    ),
                    {"deadline": time.time() + 0.3, "id": match_id},
                )
            await engine.dispose()

            watcher = next(p for p in players if p.player_id != active_id)
            async with socket(http, watcher, since=watcher.version) as ws:
                await next_update(ws)
                notifier = await app.state.dishka_container.get(Notifier)
                await notifier.publish(match_id, ChangeKind.STATE)
                data = await update_until(ws, lambda d: d["view"]["turn"]["number"] > turn_number)
        assert any(e["type"] == "TurnTimedOut" for e in data["events"])
