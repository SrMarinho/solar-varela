from __future__ import annotations

from collections.abc import Iterator

import httpx
import pytest

from solar_varela.api.security import limiter


@pytest.fixture
def limiter_on() -> Iterator[None]:
    previous = limiter.enabled
    limiter.enabled = True
    limiter.reset()
    yield
    limiter.enabled = previous
    limiter.reset()


async def test_endpoints_work_with_limiter_enabled(
    client: httpx.AsyncClient, limiter_on: None
) -> None:
    response = await client.post("/api/matches", json={"name": "Ana"})
    assert response.status_code == 201
    data = response.json()
    headers = {"Authorization": f"Bearer {data['token']}"}
    view = await client.get(f"/api/matches/{data['match_id']}/view", headers=headers)
    assert view.status_code == 200


async def test_create_is_rate_limited(client: httpx.AsyncClient, limiter_on: None) -> None:
    statuses = [
        (await client.post("/api/matches", json={"name": f"P{i}"})).status_code for i in range(12)
    ]
    assert statuses.count(201) == 10
    assert statuses[-1] == 429
