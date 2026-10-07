"""Small infrastructure adapters: clock, ids, tokens."""

from __future__ import annotations

import asyncio
import hashlib
import secrets
import smtplib
import time
import uuid
from email.message import EmailMessage

import structlog
from argon2 import PasswordHasher as Argon2
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from solar_varela.infrastructure.settings import Settings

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


class Argon2PasswordHasher:
    def __init__(self) -> None:
        self._hasher = Argon2()

    def hash(self, password: str) -> str:
        return self._hasher.hash(password)

    def verify(self, password_hash: str, password: str) -> bool:
        try:
            return self._hasher.verify(password_hash, password)
        except (VerifyMismatchError, InvalidHashError):
            return False


class SmtpEmailSender:
    """SMTP adapter. In development without an SMTP host, links are logged locally."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._log = structlog.get_logger(__name__)

    async def verification(self, email: str, username: str, token: str) -> None:
        await self._send(
            email,
            "Confirme sua conta — Solar Varela",
            username,
            "confirmar seu e-mail",
            f"{self._settings.web_base_url}/verificar-email?token={token}",
        )

    async def password_reset(self, email: str, username: str, token: str) -> None:
        await self._send(
            email,
            "Redefina sua senha — Solar Varela",
            username,
            "redefinir sua senha",
            f"{self._settings.web_base_url}/redefinir-senha?token={token}",
        )

    async def _send(
        self, recipient: str, subject: str, username: str, action: str, link: str
    ) -> None:
        if not self._settings.smtp_host:
            fields = {"recipient": recipient, "subject": subject}
            if self._settings.is_production:
                self._log.error("email_delivery_disabled", **fields)
            else:
                self._log.info("email_delivery_disabled", link=link, **fields)
            return
        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = self._settings.smtp_from
        message["To"] = recipient
        message.set_content(f"Olá, {username}. Use este link para {action}:\n\n{link}\n")
        await asyncio.to_thread(self._deliver, message)

    def _deliver(self, message: EmailMessage) -> None:
        settings = self._settings
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
            if settings.smtp_starttls:
                smtp.starttls()
            if settings.smtp_username:
                smtp.login(settings.smtp_username, settings.smtp_password)
            smtp.send_message(message)
