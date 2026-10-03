"""Notebook use cases: private to its owner, never projected to others."""

from __future__ import annotations

from solar_varela.application.notebook import NotebookData
from solar_varela.application.ports import Clock, UnitOfWork
from solar_varela.application.use_cases.common import Authenticator


class GetNotebook:
    def __init__(self, uow: UnitOfWork, auth: Authenticator) -> None:
        self._uow = uow
        self._auth = auth

    async def __call__(self, token: str, match_id: str) -> NotebookData:
        player = await self._auth.player_for(token, match_id)
        data = await self._uow.notebooks.get(player.player_id)
        return NotebookData.model_validate(data) if data else NotebookData()


class SaveNotebook:
    def __init__(self, uow: UnitOfWork, auth: Authenticator, clock: Clock) -> None:
        self._uow = uow
        self._auth = auth
        self._clock = clock

    async def __call__(self, token: str, match_id: str, data: NotebookData) -> NotebookData:
        player = await self._auth.player_for(token, match_id)
        await self._uow.notebooks.save(player.player_id, data.model_dump(), self._clock.now())
        await self._uow.commit()
        return data
