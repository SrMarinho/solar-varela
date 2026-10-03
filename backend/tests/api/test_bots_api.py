from __future__ import annotations

import asyncio
from typing import Any

import httpx

from tests.api.test_match_flow import Player, create

WAIT_SECONDS = 15.0


async def wait_for(player: Player, predicate: Any) -> dict[str, Any]:
    deadline = asyncio.get_running_loop().time() + WAIT_SECONDS
    while asyncio.get_running_loop().time() < deadline:
        response = await player.poll()
        assert response.status_code == 200, response.text
        if predicate(player.view):
            return player.view
        await asyncio.sleep(0.05)
    raise AssertionError(f"timed out; last view turn={player.view.get('turn')}")


async def host_with_bots(client: httpx.AsyncClient, **settings: Any) -> Player:
    host = await create(client, **settings)
    await host.ok({"type": "PickSuspect", "suspect_id": "celeste"})
    await host.ok({"type": "SetReady", "ready": True})
    await host.ok({"type": "AddBot", "difficulty": "normal"})
    await host.ok({"type": "AddBot", "difficulty": "facil"})
    return host


class TestBotsOverHttp:
    async def test_bots_join_ready_and_are_labelled(self, client: httpx.AsyncClient) -> None:
        host = await host_with_bots(client)
        players = host.view["players"]
        bots = [p for p in players if p["bot"]]
        assert {b["bot"] for b in bots} == {"normal", "facil"}
        assert all(b["ready"] and b["connection"] == "conectado" for b in bots)
        assert host.view["players"][0]["bot"] is None

    async def test_host_removes_bots_by_id(self, client: httpx.AsyncClient) -> None:
        host = await host_with_bots(client)
        bot_id = next(p["player_id"] for p in host.view["players"] if p["bot"])
        response = await host.send({"type": "RemoveBot", "bot_id": "x" * 32})
        assert response.status_code == 422
        await host.ok({"type": "RemoveBot", "bot_id": bot_id})
        assert len(host.view["players"]) == 2

    async def test_bots_play_their_turns(self, client: httpx.AsyncClient) -> None:
        host = await host_with_bots(client)
        await host.ok({"type": "StartMatch"})
        view = host.view
        # Whatever the order, the bots act on their own until it is the host's turn or a
        # refutation the host must answer, and the turn count moves forward.
        for _ in range(6):
            view = await wait_for(
                host,
                lambda v: (
                    v["phase"] != "em_andamento"
                    or v["turn"]["active_player_id"] == host.player_id
                    or v["affordances"]["must_show_card"] is not None
                ),
            )
            if view["phase"] != "em_andamento":
                return
            if view["affordances"]["must_show_card"]:
                card = view["affordances"]["must_show_card"]["options"][0]
                await host.ok({"type": "ShowCard", "card_id": card})
                continue
            break
        assert view["turn"]["active_player_id"] == host.player_id or view["phase"] != "em_andamento"
        await host.ok({"type": "RollDice"})
        target = host.view["affordances"]["reachable"][0]
        path = [
            f"@{p['room']}" if p["kind"] == "room" else f"{p['x']},{p['y']}" for p in target["path"]
        ]
        await host.ok({"type": "MoveTo", "path": path})
        if host.view["affordances"]["can_end_turn"]:
            number = host.view["turn"]["number"]
            await host.ok({"type": "EndTurn"})
            await wait_for(
                host,
                lambda v: (
                    v["phase"] != "em_andamento"
                    or v["turn"]["number"] > number + 1
                    or v["affordances"]["must_show_card"] is not None
                ),
            )
