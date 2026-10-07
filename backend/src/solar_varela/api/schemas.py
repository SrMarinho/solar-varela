"""HTTP request/response models that are not view models."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from solar_varela.application.client_commands import SettingsPatch

Name = Annotated[str, Field(min_length=1, max_length=24)]
MatchCode = Annotated[str, Field(min_length=6, max_length=6, pattern=r"^[A-Za-z0-9]{6}$")]
Email = Annotated[str, Field(min_length=3, max_length=254, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")]
Username = Annotated[
    str, Field(min_length=3, max_length=24, pattern=r"^[A-Za-z0-9_]+$")
]
Password = Annotated[str, Field(min_length=10, max_length=128)]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CreateMatchIn(StrictModel):
    name: Name
    settings: SettingsPatch = Field(default_factory=SettingsPatch)


class JoinMatchIn(StrictModel):
    code: MatchCode
    name: Name
    # Watch without a seat (also allowed once the match has started).
    spectator: bool = False


class CredentialsOut(BaseModel):
    match_id: str
    code: str
    player_id: str
    token: str


class ErrorOut(BaseModel):
    code: str
    reason: str


class RegisterIn(StrictModel):
    email: Email
    username: Username
    password: Password


class LoginIn(StrictModel):
    email: Email
    password: str = Field(min_length=1, max_length=128)


class TokenIn(StrictModel):
    token: str = Field(min_length=20, max_length=128)


class EmailIn(StrictModel):
    email: Email


class ResetPasswordIn(TokenIn):
    password: Password


class RenameAccountIn(StrictModel):
    username: Username


class AccountOut(BaseModel):
    id: str
    email: str
    username: str
    email_verified: bool


class AuthOut(BaseModel):
    account: AccountOut
    access_token: str
    access_expires_at: float


class AccountMetricsOut(BaseModel):
    matches: int = 0
    wins: int = 0
    win_rate: float = 0
    turns: int = 0
    suggestions: int = 0
    unrefuted: int = 0
    cards_received: int = 0
    cards_shown: int = 0
    squares_walked: int = 0
    timeouts: int = 0
    accusations_right: int = 0
    accusations_wrong: int = 0
    duration_seconds: float = 0
    avg_duration_seconds: float = 0
    avg_turns: float = 0


class HistoryItemOut(BaseModel):
    result_id: str
    match_id: str
    mode: str
    ranked: bool
    finished_at: float
    duration_seconds: float
    reason: str
    username: str
    suspect_id: str | None
    winner: bool
    bot_took_over: bool
    metrics: dict[str, object]


class HistoryOut(BaseModel):
    items: list[HistoryItemOut]
    next_cursor: float | None


class SuspectOut(BaseModel):
    id: str
    name: str
    short_name: str
    color: str
    icon: str
    start: str


class NamedOut(BaseModel):
    id: str
    name: str


class RoomOut(NamedOut):
    secret_passage_to: str | None


class RectOut(BaseModel):
    x: int
    y: int
    w: int
    h: int


class DoorOut(BaseModel):
    room: str
    x: int
    y: int


class BoardOut(BaseModel):
    width: int
    height: int
    tiles: list[tuple[int, int]]
    hall: RectOut
    rooms: dict[str, RectOut]
    doors: list[DoorOut]
    starts: dict[str, tuple[int, int]]


class AbilityOut(BaseModel):
    id: str
    name: str
    category: str
    cost: int
    cooldown: int
    target: str
    description: str
    uses: int | None


class CatalogOut(BaseModel):
    suspects: list[SuspectOut]
    weapons: list[NamedOut]
    rooms: list[RoomOut]
    board: BoardOut
    min_players: int
    max_players: int
    # Abilities of the "Habilidades" mode that can be dealt (the playable ones).
    abilities: list[AbilityOut] = []
