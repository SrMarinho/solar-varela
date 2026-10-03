"""Application-level errors (mapped to HTTP by the API layer)."""

from __future__ import annotations


class ApplicationError(Exception):
    code = "APPLICATION_ERROR"
    reason = "Erro."

    def __init__(self, reason: str | None = None) -> None:
        super().__init__(reason or self.reason)
        if reason:
            self.reason = reason


class Unauthorized(ApplicationError):
    code = "UNAUTHORIZED"
    reason = "Credenciais inválidas."


class NotFound(ApplicationError):
    code = "NOT_FOUND"
    reason = "Partida não encontrada."


class InvalidCommand(ApplicationError):
    code = "INVALID_COMMAND"
    reason = "Comando inválido."
