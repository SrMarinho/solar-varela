"""Small infrastructure adapters: clock, ids, tokens."""

from __future__ import annotations

import hashlib
import secrets
import time
import uuid

CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O/1/I
CODE_LENGTH = 6
TOKEN_BYTES = 32


class SystemClock:
    def now(self) -> float:
        return time.time()


class SecureIdGenerator:
    def new_id(self) -> str:
        return uuid.uuid4().hex

    def new_code(self) -> str:
        return "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))

    def new_seed(self) -> int:
        return secrets.randbits(63)


class Sha256TokenService:
    """Opaque bearer tokens. Only the SHA-256 digest is persisted, so a database leak
    does not expose usable credentials (tokens have 256 bits of entropy, no salt needed)."""

    def issue(self) -> tuple[str, str]:
        token = secrets.token_urlsafe(TOKEN_BYTES)
        return token, self.hash(token)

    def hash(self, token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()
