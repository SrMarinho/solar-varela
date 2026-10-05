"""HTTP request/response models that are not view models."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from solar_varela.application.client_commands import SettingsPatch

Name = Annotated[str, Field(min_length=1, max_length=24)]
MatchCode = Annotated[str, Field(min_length=6, max_length=6, pattern=r"^[A-Za-z0-9]{6}$")]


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
