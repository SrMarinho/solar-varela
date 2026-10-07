from __future__ import annotations

import asyncio

import httpx

from tests.api.test_match_flow import Player


async def register(client: httpx.AsyncClient, username: str = "Detetive") -> dict[str, object]:
    response = await client.post(
        "/api/auth/register",
        json={
            "email": f"{username.casefold()}@example.com",
            "username": username,
            "password": "senha-muito-segura",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


class TestAccounts:
    async def test_register_login_refresh_and_private_profile(
        self, client: httpx.AsyncClient
    ) -> None:
        created = await register(client)
        token = str(created["access_token"])
        old_refresh = client.cookies.get("sv_refresh")
        headers = {"Authorization": f"Bearer {token}"}
        me = await client.get("/api/me", headers=headers)
        assert me.status_code == 200
        assert me.json()["username"] == "Detetive"
        assert me.json()["email_verified"] is False

        refreshed = await client.post("/api/auth/refresh")
        assert refreshed.status_code == 200
        assert refreshed.json()["access_token"] != token
        assert (await client.get("/api/me", headers=headers)).status_code == 401

        reused = await client.post(
            "/api/auth/refresh", headers={"Cookie": f"sv_refresh={old_refresh}"}
        )
        assert reused.status_code == 401
        rotated_headers = {"Authorization": f"Bearer {refreshed.json()['access_token']}"}
        assert (await client.get("/api/me", headers=rotated_headers)).status_code == 401

        logged_in = await client.post(
            "/api/auth/login",
            json={"email": "detetive@example.com", "password": "senha-muito-segura"},
        )
        assert logged_in.status_code == 200

    async def test_duplicate_identity_and_generic_forgot_password(
        self, client: httpx.AsyncClient
    ) -> None:
        await register(client)
        duplicate = await client.post(
            "/api/auth/register",
            json={
                "email": "DETETIVE@example.com",
                "username": "Outro",
                "password": "senha-muito-segura",
            },
        )
        assert duplicate.status_code == 409
        assert (
            await client.post(
                "/api/auth/forgot-password", json={"email": "ninguém@example.com"}
            )
        ).status_code == 204

    async def test_account_is_linked_but_guests_still_work(
        self, client: httpx.AsyncClient
    ) -> None:
        account = await register(client)
        headers = {"Authorization": f"Bearer {account['access_token']}"}
        linked = await client.post(
            "/api/matches", json={"name": "Ignorado", "settings": {}}, headers=headers
        )
        assert linked.status_code == 201
        duplicate = await client.post(
            "/api/matches/join",
            json={"code": linked.json()["code"], "name": "Ignorado"},
            headers=headers,
        )
        assert duplicate.status_code == 409
        guest = await client.post("/api/matches", json={"name": "Convidado", "settings": {}})
        assert guest.status_code == 201

        stats = await client.get("/api/me/stats", headers=headers)
        assert stats.status_code == 200
        assert stats.json()["matches"] == 0
        history = await client.get("/api/me/history", headers=headers)
        assert history.json() == {"items": [], "next_cursor": None}

    async def test_finished_linked_match_updates_history_and_metrics(
        self, client: httpx.AsyncClient
    ) -> None:
        account = await register(client)
        account_headers = {"Authorization": f"Bearer {account['access_token']}"}
        response = await client.post(
            "/api/matches",
            json={"name": "ignored", "settings": {}},
            headers=account_headers,
        )
        data = response.json()
        host = Player(
            client, data["match_id"], data["player_id"], data["token"], data["code"]
        )
        await host.ok({"type": "PickSuspect", "suspect_id": "celeste"})
        await host.ok({"type": "SetReady", "ready": True})
        await host.ok({"type": "AddBot", "difficulty": "facil"})
        await host.ok({"type": "AddBot", "difficulty": "facil"})
        await host.ok({"type": "StartMatch"})
        await host.ok({"type": "HandOverToBot"})
        deadline = asyncio.get_running_loop().time() + 15
        while asyncio.get_running_loop().time() < deadline:
            await host.poll()
            if host.view["phase"] == "finalizada":
                break
            await asyncio.sleep(0.05)
        assert host.view["phase"] == "finalizada"

        history = (await client.get("/api/me/history", headers=account_headers)).json()
        assert len(history["items"]) == 1
        assert "hand" not in history["items"][0]["metrics"]
        stats = (await client.get("/api/me/stats", headers=account_headers)).json()
        assert stats["matches"] == 1
        assert stats["turns"] >= 1
