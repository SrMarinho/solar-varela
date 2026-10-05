from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import httpx
import pytest


@dataclass
class Player:
    http: httpx.AsyncClient
    match_id: str
    player_id: str
    token: str
    code: str
    seq: int = 0
    version: int = 0
    view: dict[str, Any] = field(default_factory=dict)

    @property
    def headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"}

    async def send(self, command: dict[str, Any], expected: int | None = None) -> httpx.Response:
        self.seq += 1
        body: dict[str, Any] = {"command": command, "client_seq": self.seq}
        if expected is not None:
            body["expected_version"] = expected
        response = await self.http.post(
            f"/api/matches/{self.match_id}/commands", json=body, headers=self.headers
        )
        if response.status_code == 200:
            self.view = response.json()["view"]
            self.version = self.view["version"]
        return response

    async def ok(self, command: dict[str, Any]) -> dict[str, Any]:
        response = await self.send(command)
        assert response.status_code == 200, response.text
        return response.json()

    async def poll(self, since: int = 0) -> httpx.Response:
        response = await self.http.get(
            f"/api/matches/{self.match_id}/view", params={"since": since}, headers=self.headers
        )
        if response.status_code == 200:
            self.view = response.json()["view"]
            self.version = self.view["version"]
        return response


async def create(http: httpx.AsyncClient, name: str = "Ana", **settings: Any) -> Player:
    response = await http.post("/api/matches", json={"name": name, "settings": settings})
    assert response.status_code == 201, response.text
    data = response.json()
    return Player(http, data["match_id"], data["player_id"], data["token"], data["code"])


async def join(http: httpx.AsyncClient, code: str, name: str) -> Player:
    response = await http.post("/api/matches/join", json={"code": code, "name": name})
    assert response.status_code == 201, response.text
    data = response.json()
    return Player(http, data["match_id"], data["player_id"], data["token"], data["code"])


async def started_match(http: httpx.AsyncClient, n: int = 3) -> list[Player]:
    host = await create(http)
    players = [host] + [await join(http, host.code, f"P{i}") for i in range(2, n + 1)]
    for player, suspect in zip(players, ["celeste", "otavio", "henrique", "odette"], strict=False):
        await player.ok({"type": "PickSuspect", "suspect_id": suspect})
        await player.ok({"type": "SetReady", "ready": True})
    await host.ok({"type": "StartMatch"})
    for player in players:
        assert (await player.poll()).status_code == 200
    return players


def by_id(players: list[Player], player_id: str) -> Player:
    return next(p for p in players if p.player_id == player_id)


class TestAuthAndValidation:
    async def test_catalog_is_public(self, client: httpx.AsyncClient) -> None:
        response = await client.get("/api/catalog")
        assert response.status_code == 200
        data = response.json()
        assert len(data["suspects"]) == 6
        assert data["board"]["width"] == 25

    async def test_missing_and_wrong_token(self, client: httpx.AsyncClient) -> None:
        host = await create(client)
        url = f"/api/matches/{host.match_id}/view"
        assert (await client.get(url)).status_code == 401
        bad = await client.get(url, headers={"Authorization": "Bearer nope"})
        assert bad.status_code == 401
        assert "nope" not in bad.text

    async def test_token_of_other_match_is_rejected(self, client: httpx.AsyncClient) -> None:
        a = await create(client, "A")
        b = await create(client, "B")
        response = await client.get(f"/api/matches/{b.match_id}/view", headers=a.headers)
        assert response.status_code == 401

    async def test_join_unknown_code(self, client: httpx.AsyncClient) -> None:
        response = await client.post("/api/matches/join", json={"code": "ZZZZZZ", "name": "X"})
        assert response.status_code == 404

    async def test_server_only_commands_cannot_be_forged(self, client: httpx.AsyncClient) -> None:
        host = await create(client)
        for forged in ("CreateMatch", "JoinLobby", "TimeoutExpired"):
            response = await host.send({"type": forged})
            assert response.status_code == 422

    async def test_extra_fields_rejected(self, client: httpx.AsyncClient) -> None:
        host = await create(client)
        response = await host.send({"type": "SetReady", "ready": True, "player_id": "evil"})
        assert response.status_code == 422

    async def test_invalid_name_and_match_id(self, client: httpx.AsyncClient) -> None:
        assert (await client.post("/api/matches", json={"name": ""})).status_code == 422
        assert (await client.post("/api/matches", json={"name": "x" * 40})).status_code == 422
        response = await client.get("/api/matches/../../etc/view")
        assert response.status_code in (404, 422)

    async def test_security_headers(self, client: httpx.AsyncClient) -> None:
        response = await client.get("/api/health")
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["x-frame-options"] == "DENY"
        assert "default-src 'none'" in response.headers["content-security-policy"]


class TestFlow:
    async def test_full_lobby_and_turn_flow(self, client: httpx.AsyncClient) -> None:
        players = await started_match(client, 3)
        host = players[0]
        assert host.view["phase"] == "em_andamento"
        active = by_id(players, host.view["turn"]["active_player_id"])
        assert active.view["affordances"]["can_roll"] is True

        others = [p for p in players if p is not active]
        assert others[0].view["affordances"]["can_roll"] is False
        response = await others[0].send({"type": "RollDice"})
        assert response.status_code == 409
        assert response.json()["code"] == "NOT_YOUR_TURN"

        update = await active.ok({"type": "RollDice"})
        reachable = update["view"]["affordances"]["reachable"]
        assert reachable
        target = reachable[0]
        path = [
            f"@{p['room']}" if p["kind"] == "room" else f"{p['x']},{p['y']}" for p in target["path"]
        ]
        await active.ok({"type": "MoveTo", "path": path})
        await active.ok({"type": "EndTurn"})
        response = await others[0].poll(since=0)
        texts = [e["text"] for e in response.json()["events"] if e["text"]]
        assert any("tirou" in t for t in texts)

    async def test_hands_are_private_over_http(self, client: httpx.AsyncClient) -> None:
        players = await started_match(client, 4)
        hands = {p.player_id: set(p.view["me"]["hand"]) for p in players}
        for player in players:
            response = await player.poll(since=0)
            body = response.json()
            for event in body["events"]:
                if event["type"] == "HandDealt":
                    assert event["data"]["player_id"] == player.player_id
                assert event["type"] != "EnvelopeSealed"
            assert set(body["view"]["me"]["hand"]) == hands[player.player_id]
            assert body["view"]["me"]["envelope"] is None

    async def test_poll_returns_204_when_unchanged(self, client: httpx.AsyncClient) -> None:
        host = await create(client)
        first = await host.poll()
        assert first.status_code == 200
        again = await host.poll(since=host.version)
        assert again.status_code == 204

    async def test_stale_version_and_idempotent_retry(self, client: httpx.AsyncClient) -> None:
        host = await create(client)
        await host.poll()
        stale = await host.send({"type": "PickSuspect", "suspect_id": "iris"}, expected=0)
        assert stale.status_code == 409
        assert stale.json()["code"] == "STALE_VERSION"

        await host.ok({"type": "PickSuspect", "suspect_id": "iris"})
        version = host.version
        host.seq -= 1  # resend the same client_seq
        retry = await host.send({"type": "PickSuspect", "suspect_id": "bento"})
        assert retry.status_code == 200
        assert retry.json()["view"]["version"] == version
        assert retry.json()["view"]["me"]["suspect_id"] == "iris"

    async def test_leave_revokes_token(self, client: httpx.AsyncClient) -> None:
        host = await create(client)
        guest = await join(client, host.code, "Bia")
        response = await guest.send({"type": "LeaveMatch"})
        assert response.status_code == 204
        assert (await guest.poll()).status_code == 401
        await host.poll()
        assert len(host.view["players"]) == 1


class TestNotebook:
    async def test_notebook_is_private_and_validated(self, client: httpx.AsyncClient) -> None:
        host = await create(client)
        guest = await join(client, host.code, "Bia")
        url = f"/api/matches/{host.match_id}/notebook"
        data = {
            "marks": {"revolver": {guest.player_id: {"mark": "tem", "auto": False}}},
            "notes": {"revolver": "Bia mostrou"},
            "general_notes": "",
            "auto_mark": True,
        }
        saved = await client.put(url, json=data, headers=host.headers)
        assert saved.status_code == 200
        mine = await client.get(url, headers=host.headers)
        assert mine.json()["notes"]["revolver"] == "Bia mostrou"
        theirs = await client.get(url, headers=guest.headers)
        assert theirs.json()["notes"] == {}

        bad = dict(data, marks={"not-a-card": {}})
        assert (await client.put(url, json=bad, headers=host.headers)).status_code == 422
        huge = dict(data, general_notes="x" * 5000)
        assert (await client.put(url, json=huge, headers=host.headers)).status_code == 422


@pytest.mark.parametrize("n", [3, 6])
async def test_start_with_various_sizes(client: httpx.AsyncClient, n: int) -> None:
    host = await create(client)
    players = [host] + [await join(client, host.code, f"P{i}") for i in range(2, n + 1)]
    suspects = ["celeste", "otavio", "henrique", "odette", "iris", "bento"]
    for player, suspect in zip(players, suspects, strict=False):
        await player.ok({"type": "PickSuspect", "suspect_id": suspect})
        await player.ok({"type": "SetReady", "ready": True})
    update = await host.ok({"type": "StartMatch"})
    assert update["view"]["phase"] == "em_andamento"
    assert len(update["view"]["me"]["hand"]) == 18 // n


class TestSpectator:
    async def test_watches_a_match_in_progress_without_seeing_hands(
        self, client: httpx.AsyncClient
    ) -> None:
        players = await started_match(client)
        response = await client.post(
            "/api/matches/join",
            json={"code": players[0].code, "name": "Vó", "spectator": True},
        )
        assert response.status_code == 201, response.text
        data = response.json()
        watcher = Player(client, data["match_id"], data["player_id"], data["token"], data["code"])
        assert (await watcher.poll()).status_code == 200
        view = watcher.view
        assert view["me"]["spectator"] and view["me"]["hand"] == []
        assert view["watch"] == {"full": False, "players": [], "envelope": None}
        assert [s["name"] for s in view["spectators"]] == ["Vó"]
        refused = await watcher.send({"type": "RollDice"})
        assert refused.json()["code"] == "NOT_IN_MATCH"
