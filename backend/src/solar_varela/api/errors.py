"""Map domain/application errors to HTTP responses without leaking internals."""

from __future__ import annotations

import structlog
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded

from solar_varela.application.errors import ApplicationError, NotFound, Unauthorized
from solar_varela.domain.errors import DomainError, ErrorCode

log = structlog.get_logger()

_UNPROCESSABLE = {
    ErrorCode.UNKNOWN_SUSPECT,
    ErrorCode.UNKNOWN_WEAPON,
    ErrorCode.UNKNOWN_ROOM,
    ErrorCode.INVALID_SETTINGS,
    ErrorCode.UNKNOWN_COMMAND,
    ErrorCode.INCOMPLETE,
}


def _error(status: int, code: str, reason: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"code": code, "reason": reason})


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(DomainError)
    async def domain_error(request: Request, exc: DomainError) -> JSONResponse:
        status = 422 if exc.code in _UNPROCESSABLE else 409
        return _error(status, exc.code.value, exc.reason)

    @app.exception_handler(ApplicationError)
    async def application_error(request: Request, exc: ApplicationError) -> JSONResponse:
        status = 401 if isinstance(exc, Unauthorized) else 404 if isinstance(exc, NotFound) else 400
        return _error(status, exc.code, exc.reason)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        # Do not echo the submitted input back (could contain tokens or garbage).
        fields = sorted({".".join(str(p) for p in e.get("loc", ())) for e in exc.errors()})
        return _error(422, "VALIDATION_ERROR", "Dados inválidos: " + ", ".join(fields[:5]))

    @app.exception_handler(RateLimitExceeded)
    async def rate_limited(request: Request, exc: RateLimitExceeded) -> JSONResponse:
        return _error(429, "RATE_LIMITED", "Muitas requisições. Aguarde um instante.")

    @app.exception_handler(Exception)
    async def unexpected(request: Request, exc: Exception) -> JSONResponse:
        log.exception("unhandled_error", path=request.url.path)
        return _error(500, "INTERNAL_ERROR", "Erro interno.")
