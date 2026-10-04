"""Application-level errors (mapped to HTTP by the API layer)."""

from __future__ import annotations


class ApplicationError(Exception):
    code = "APPLICATION_ERROR"
    reason = "Erro."
    status = 400

    def __init__(self, reason: str | None = None) -> None:
        super().__init__(reason or self.reason)
        if reason:
            self.reason = reason


class Unauthorized(ApplicationError):
    code = "UNAUTHORIZED"
    status = 401
    reason = "Credenciais inválidas."


class NotFound(ApplicationError):
    code = "NOT_FOUND"
    status = 404
    reason = "Partida não encontrada."


class InvalidCommand(ApplicationError):
    code = "INVALID_COMMAND"
    reason = "Comando inválido."


class NotFinished(ApplicationError):
    code = "MATCH_NOT_FINISHED"
    reason = "O relatório fica disponível quando a partida termina."
    status = 409
