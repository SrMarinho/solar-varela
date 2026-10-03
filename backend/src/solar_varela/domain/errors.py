"""Domain errors. Each carries a stable code (GDD 5.1) and a human reason (pt-BR)."""

from __future__ import annotations

from enum import StrEnum


class ErrorCode(StrEnum):
    LOBBY_FULL = "LOBBY_FULL"
    MATCH_STARTED = "MATCH_STARTED"
    MATCH_NOT_RUNNING = "MATCH_NOT_RUNNING"
    SUSPECT_TAKEN = "SUSPECT_TAKEN"
    UNKNOWN_SUSPECT = "UNKNOWN_SUSPECT"
    UNKNOWN_WEAPON = "UNKNOWN_WEAPON"
    UNKNOWN_ROOM = "UNKNOWN_ROOM"
    NO_SUSPECT = "NO_SUSPECT"
    NOT_HOST = "NOT_HOST"
    NOT_ENOUGH_PLAYERS = "NOT_ENOUGH_PLAYERS"
    NOT_ALL_READY = "NOT_ALL_READY"
    NOT_IN_MATCH = "NOT_IN_MATCH"
    NOT_YOUR_TURN = "NOT_YOUR_TURN"
    INVALID_PHASE = "INVALID_PHASE"
    INVALID_PATH = "INVALID_PATH"
    BLOCKED = "BLOCKED"
    TOO_FAR = "TOO_FAR"
    NO_PASSAGE = "NO_PASSAGE"
    NOT_ALLOWED = "NOT_ALLOWED"
    NOT_IN_ROOM = "NOT_IN_ROOM"
    ALREADY_SUGGESTED = "ALREADY_SUGGESTED"
    REPEAT_ROOM = "REPEAT_ROOM"
    NOT_REFUTER = "NOT_REFUTER"
    INVALID_CARD = "INVALID_CARD"
    REFUTATION_PENDING = "REFUTATION_PENDING"
    ALREADY_ACCUSED = "ALREADY_ACCUSED"
    INCOMPLETE = "INCOMPLETE"
    INVALID_SETTINGS = "INVALID_SETTINGS"
    NOTHING_TO_TIME_OUT = "NOTHING_TO_TIME_OUT"
    STALE_VERSION = "STALE_VERSION"
    UNKNOWN_COMMAND = "UNKNOWN_COMMAND"


class DomainError(Exception):
    """Raised by the engine when a command is not valid in the current state."""

    def __init__(self, code: ErrorCode, reason: str) -> None:
        super().__init__(f"{code}: {reason}")
        self.code = code
        self.reason = reason
