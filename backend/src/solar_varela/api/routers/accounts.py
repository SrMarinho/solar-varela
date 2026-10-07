"""Account authentication and private profile endpoints."""

from __future__ import annotations

from typing import Annotated

from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.security import HTTPAuthorizationCredentials

from solar_varela.api.schemas import (
    AccountMetricsOut,
    AccountOut,
    AuthOut,
    EmailIn,
    ErrorOut,
    HistoryOut,
    LoginIn,
    RegisterIn,
    RenameAccountIn,
    ResetPasswordIn,
    TokenIn,
)
from solar_varela.api.security import bearer_scheme, bearer_token, limiter
from solar_varela.application.errors import Unauthorized
from solar_varela.application.ports import AccountRecord, UnitOfWork
from solar_varela.application.use_cases.accounts import (
    AccountAuthenticator,
    ForgotPassword,
    LoginAccount,
    LogoutAccount,
    RefreshAccountSession,
    RegisterAccount,
    RenameAccount,
    ResendVerification,
    ResetPassword,
    SessionTokens,
    VerifyEmail,
)
from solar_varela.infrastructure.settings import Settings, get_settings

router = APIRouter(prefix="/api", tags=["account"], route_class=DishkaRoute)
Bearer = Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)]
ERRORS: dict[int | str, dict[str, object]] = {
    400: {"model": ErrorOut},
    401: {"model": ErrorOut},
    409: {"model": ErrorOut},
    422: {"model": ErrorOut},
    429: {"model": ErrorOut},
}
REFRESH_COOKIE = "sv_refresh"


def _trusted_origin(request: Request, settings: Settings) -> None:
    origin = request.headers.get("origin")
    if origin is not None and origin.rstrip("/") not in {
        allowed.rstrip("/") for allowed in settings.cors_origins
    }:
        raise Unauthorized()


def _account(account: AccountRecord) -> AccountOut:
    return AccountOut(
        id=account.account_id,
        email=account.email,
        username=account.username,
        email_verified=account.email_verified_at is not None,
    )


def _auth(
    response: Response, account: AccountRecord, tokens: SessionTokens, settings: Settings
) -> AuthOut:
    response.set_cookie(
        REFRESH_COOKIE,
        tokens.refresh_token,
        max_age=30 * 24 * 60 * 60,
        httponly=True,
        secure=settings.is_production,
        samesite="lax",
        path="/api/auth",
    )
    return AuthOut(
        account=_account(account),
        access_token=tokens.access_token,
        access_expires_at=tokens.access_expires_at,
    )


@router.post("/auth/register", status_code=201, response_model=AuthOut, responses=ERRORS)
@limiter.limit(lambda: get_settings().rate_limit_auth)
async def register(
    request: Request,
    response: Response,
    body: RegisterIn,
    use_case: FromDishka[RegisterAccount],
    settings: FromDishka[Settings],
) -> AuthOut:
    account, tokens = await use_case(body.email, body.username, body.password)
    return _auth(response, account, tokens, settings)


@router.post("/auth/login", response_model=AuthOut, responses=ERRORS)
@limiter.limit(lambda: get_settings().rate_limit_auth)
async def login(
    request: Request,
    response: Response,
    body: LoginIn,
    use_case: FromDishka[LoginAccount],
    settings: FromDishka[Settings],
) -> AuthOut:
    account, tokens = await use_case(body.email, body.password)
    return _auth(response, account, tokens, settings)


@router.post("/auth/refresh", response_model=AuthOut, responses=ERRORS)
@limiter.limit(lambda: get_settings().rate_limit_auth)
async def refresh(
    request: Request,
    response: Response,
    use_case: FromDishka[RefreshAccountSession],
    settings: FromDishka[Settings],
) -> AuthOut:
    _trusted_origin(request, settings)
    account, tokens = await use_case(request.cookies.get(REFRESH_COOKIE, ""))
    return _auth(response, account, tokens, settings)


@router.post("/auth/logout", status_code=204, responses=ERRORS)
async def logout(
    request: Request,
    response: Response,
    use_case: FromDishka[LogoutAccount],
    settings: FromDishka[Settings],
) -> None:
    _trusted_origin(request, settings)
    await use_case(request.cookies.get(REFRESH_COOKIE))
    response.delete_cookie(REFRESH_COOKIE, path="/api/auth")


@router.post("/auth/verify-email", status_code=204, responses=ERRORS)
async def verify_email(body: TokenIn, use_case: FromDishka[VerifyEmail]) -> None:
    await use_case(body.token)


@router.post("/auth/resend-verification", status_code=204, responses=ERRORS)
@limiter.limit(lambda: get_settings().rate_limit_auth)
async def resend_verification(
    request: Request,
    auth: Bearer,
    authenticator: FromDishka[AccountAuthenticator],
    use_case: FromDishka[ResendVerification],
) -> None:
    await use_case(await authenticator.required(bearer_token(auth)))


@router.post("/auth/forgot-password", status_code=204, responses=ERRORS)
@limiter.limit(lambda: get_settings().rate_limit_auth)
async def forgot_password(
    request: Request, body: EmailIn, use_case: FromDishka[ForgotPassword]
) -> None:
    await use_case(body.email)


@router.post("/auth/reset-password", status_code=204, responses=ERRORS)
@limiter.limit(lambda: get_settings().rate_limit_auth)
async def reset_password(
    request: Request, body: ResetPasswordIn, use_case: FromDishka[ResetPassword]
) -> None:
    await use_case(body.token, body.password)


@router.get("/me", response_model=AccountOut, responses=ERRORS)
async def me(auth: Bearer, authenticator: FromDishka[AccountAuthenticator]) -> AccountOut:
    return _account(await authenticator.required(bearer_token(auth)))


@router.patch("/me", response_model=AccountOut, responses=ERRORS)
async def rename(
    body: RenameAccountIn,
    auth: Bearer,
    authenticator: FromDishka[AccountAuthenticator],
    use_case: FromDishka[RenameAccount],
) -> AccountOut:
    account = await authenticator.required(bearer_token(auth))
    return _account(await use_case(account, body.username))


@router.get("/me/stats", response_model=AccountMetricsOut, responses=ERRORS)
async def stats(
    auth: Bearer,
    authenticator: FromDishka[AccountAuthenticator],
    uow: FromDishka[UnitOfWork],
) -> AccountMetricsOut:
    account = await authenticator.required(bearer_token(auth))
    return AccountMetricsOut.model_validate(await uow.results.metrics(account.account_id))


@router.get("/me/history", response_model=HistoryOut, responses=ERRORS)
async def history(
    auth: Bearer,
    authenticator: FromDishka[AccountAuthenticator],
    uow: FromDishka[UnitOfWork],
    before: Annotated[float | None, Query(gt=0)] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> HistoryOut:
    account = await authenticator.required(bearer_token(auth))
    rows = await uow.results.history(account.account_id, before=before, limit=limit + 1)
    has_more = len(rows) > limit
    items = rows[:limit]
    return HistoryOut(
        items=items,
        next_cursor=items[-1]["finished_at"] if has_more and items else None,
    )
