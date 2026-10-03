"""Bearer auth extraction, rate limiting and security headers."""

from __future__ import annotations

import hashlib
from collections.abc import Awaitable, Callable

from fastapi import Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from slowapi import Limiter
from slowapi.util import get_remote_address

from solar_varela.application.errors import Unauthorized

bearer_scheme = HTTPBearer(auto_error=False, description="Token recebido ao criar/entrar")

MAX_TOKEN_LENGTH = 128


def bearer_token(credentials: HTTPAuthorizationCredentials | None) -> str:
    if credentials is None or not credentials.credentials:
        raise Unauthorized()
    token = credentials.credentials
    if len(token) > MAX_TOKEN_LENGTH:
        raise Unauthorized()
    return token


def rate_limit_key(request: Request) -> str:
    """Per-credential bucket when authenticated (hashed: never keep raw tokens in memory
    keys), otherwise per client address."""
    header = request.headers.get("authorization", "")
    if header.lower().startswith("bearer ") and len(header) <= MAX_TOKEN_LENGTH + 7:
        return "t:" + hashlib.sha256(header[7:].encode()).hexdigest()[:32]
    return "ip:" + get_remote_address(request)


limiter = Limiter(key_func=rate_limit_key, headers_enabled=False)

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Resource-Policy": "same-site",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Cache-Control": "no-store",
}


async def security_headers(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    response = await call_next(request)
    for key, value in SECURITY_HEADERS.items():
        response.headers.setdefault(key, value)
    if request.url.path.startswith(("/docs", "/redoc")):
        return response
    response.headers.setdefault(
        "Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'"
    )
    return response
