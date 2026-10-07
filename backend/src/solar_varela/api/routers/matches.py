"""Match endpoints: create, join, commands, polling view, notebook, report."""

from __future__ import annotations

from typing import Annotated

from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, Depends, Path, Query, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials

from solar_varela.api.schemas import CreateMatchIn, CredentialsOut, ErrorOut, JoinMatchIn
from solar_varela.api.security import bearer_scheme, bearer_token, limiter
from solar_varela.application.client_commands import CommandEnvelope
from solar_varela.application.notebook import NotebookData
from solar_varela.application.projection.view import ViewUpdate
from solar_varela.application.report.view import MatchReport
from solar_varela.application.use_cases.accounts import AccountAuthenticator
from solar_varela.application.use_cases.matches import (
    CreateMatch,
    GetView,
    JoinMatch,
    SubmitCommand,
)
from solar_varela.application.use_cases.notebook import GetNotebook, SaveNotebook
from solar_varela.application.use_cases.report import GetMatchReport
from solar_varela.infrastructure.settings import get_settings

router = APIRouter(prefix="/api/matches", tags=["matches"], route_class=DishkaRoute)

MatchId = Annotated[str, Path(pattern=r"^[0-9a-f]{32}$")]
Since = Annotated[int, Query(ge=0, le=2**31)]
Bearer = Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)]

ERRORS: dict[int | str, dict[str, object]] = {
    401: {"model": ErrorOut},
    404: {"model": ErrorOut},
    409: {"model": ErrorOut},
    422: {"model": ErrorOut},
    429: {"model": ErrorOut},
}


@router.post(
    "", status_code=status.HTTP_201_CREATED, response_model=CredentialsOut, responses=ERRORS
)
@limiter.limit(lambda: get_settings().rate_limit_create)
async def create_match(
    request: Request,
    body: CreateMatchIn,
    auth: Bearer,
    account_auth: FromDishka[AccountAuthenticator],
    use_case: FromDishka[CreateMatch],
) -> CredentialsOut:
    account = await account_auth.optional(bearer_token(auth) if auth else None)
    name = account.username if account else body.name
    return _out(
        await use_case(
            name,
            body.settings.model_dump(exclude_unset=True),
            account_id=account.account_id if account else None,
        )
    )


@router.post(
    "/join", status_code=status.HTTP_201_CREATED, response_model=CredentialsOut, responses=ERRORS
)
@limiter.limit(lambda: get_settings().rate_limit_join)
async def join_match(
    request: Request,
    body: JoinMatchIn,
    auth: Bearer,
    account_auth: FromDishka[AccountAuthenticator],
    use_case: FromDishka[JoinMatch],
) -> CredentialsOut:
    account = await account_auth.optional(bearer_token(auth) if auth else None)
    name = account.username if account else body.name
    return _out(
        await use_case(
            body.code,
            name,
            spectator=body.spectator,
            account_id=account.account_id if account else None,
        )
    )


@router.post(
    "/{match_id}/commands",
    response_model=ViewUpdate,
    responses={**ERRORS, 204: {"description": "Saiu da partida"}},
)
@limiter.limit(lambda: get_settings().rate_limit_commands)
async def submit_command(
    request: Request,
    match_id: MatchId,
    body: CommandEnvelope,
    auth: Bearer,
    use_case: FromDishka[SubmitCommand],
    since: Since = 0,
) -> ViewUpdate | Response:
    update = await use_case(bearer_token(auth), match_id, body, since)
    return update if update is not None else Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/{match_id}/view",
    response_model=ViewUpdate,
    responses={**ERRORS, 204: {"description": "Sem mudanças desde a versão informada"}},
)
@limiter.limit(lambda: get_settings().rate_limit_view)
async def get_view(
    request: Request,
    match_id: MatchId,
    auth: Bearer,
    use_case: FromDishka[GetView],
    since: Since = 0,
) -> ViewUpdate | Response:
    update = await use_case(bearer_token(auth), match_id, since)
    return update if update is not None else Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{match_id}/notebook", response_model=NotebookData, responses=ERRORS)
@limiter.limit(lambda: get_settings().rate_limit_view)
async def get_notebook(
    request: Request, match_id: MatchId, auth: Bearer, use_case: FromDishka[GetNotebook]
) -> NotebookData:
    return await use_case(bearer_token(auth), match_id)


@router.put("/{match_id}/notebook", response_model=NotebookData, responses=ERRORS)
@limiter.limit(lambda: get_settings().rate_limit_commands)
async def save_notebook(
    request: Request,
    match_id: MatchId,
    body: NotebookData,
    auth: Bearer,
    use_case: FromDishka[SaveNotebook],
) -> NotebookData:
    return await use_case(bearer_token(auth), match_id, body)


@router.get("/{match_id}/report", response_model=MatchReport, responses=ERRORS)
@limiter.limit(lambda: get_settings().rate_limit_view)
async def get_report(
    request: Request, match_id: MatchId, auth: Bearer, use_case: FromDishka[GetMatchReport]
) -> MatchReport:
    return await use_case(bearer_token(auth), match_id)


def _out(credentials: object) -> CredentialsOut:
    return CredentialsOut.model_validate(credentials, from_attributes=True)
