"""End-of-match report: everyone in the match may read it once it is over."""

from __future__ import annotations

from solar_varela.application.errors import NotFinished, NotFound
from solar_varela.application.ports import MAX_EVENTS_PER_READ, UnitOfWork
from solar_varela.application.report.builder import build_report
from solar_varela.application.report.view import MatchReport
from solar_varela.application.use_cases.common import Authenticator
from solar_varela.domain.events import RecordedEvent
from solar_varela.domain.state import MatchPhase


class GetMatchReport:
    def __init__(self, uow: UnitOfWork, auth: Authenticator) -> None:
        self._uow = uow
        self._auth = auth

    async def __call__(self, token: str, match_id: str) -> MatchReport:
        await self._auth.player_for(token, match_id)
        state = await self._uow.matches.get(match_id)
        if state is None:
            raise NotFound()
        if state.phase is not MatchPhase.FINALIZADA:
            raise NotFinished()
        records: list[RecordedEvent] = []
        while True:
            since = records[-1].version if records else state.round_start_version
            chunk = await self._uow.matches.events_since(match_id, since)
            records.extend(chunk)
            if len(chunk) < MAX_EVENTS_PER_READ:
                break
        return build_report(state, records)
