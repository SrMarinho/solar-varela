"""Static catalog: cards and board topology. Single source of truth for every client."""

from __future__ import annotations

from functools import lru_cache

from fastapi import APIRouter, Response

from solar_varela.api.schemas import (
    BoardOut,
    CatalogOut,
    DoorOut,
    NamedOut,
    RectOut,
    RoomOut,
    SuspectOut,
)
from solar_varela.domain.board import BOARD, coords
from solar_varela.domain.board.layout import (
    DOORS,
    HALL_RECT,
    HEIGHT,
    ROOM_RECTS,
    START_TILES,
    WIDTH,
)
from solar_varela.domain.catalog import MAX_PLAYERS, MIN_PLAYERS, ROOMS, SUSPECTS, WEAPONS

router = APIRouter(prefix="/api", tags=["catalog"])


@lru_cache(maxsize=1)
def build_catalog() -> CatalogOut:
    def rect(r: object) -> RectOut:
        return RectOut.model_validate(r, from_attributes=True)

    return CatalogOut(
        suspects=[SuspectOut.model_validate(s, from_attributes=True) for s in SUSPECTS],
        weapons=[NamedOut(id=w.id, name=w.name) for w in WEAPONS],
        rooms=[RoomOut(id=r.id, name=r.name, secret_passage_to=r.secret_passage_to) for r in ROOMS],
        board=BoardOut(
            width=WIDTH,
            height=HEIGHT,
            tiles=sorted(coords(t) for t in BOARD.tiles),
            hall=rect(HALL_RECT),
            rooms={room: rect(r) for room, r in ROOM_RECTS.items()},
            doors=[DoorOut(room=room, x=x, y=y) for room, x, y in DOORS],
            starts=dict(START_TILES),
        ),
        min_players=MIN_PLAYERS,
        max_players=MAX_PLAYERS,
    )


@router.get("/catalog", response_model=CatalogOut)
async def catalog(response: Response) -> CatalogOut:
    response.headers["Cache-Control"] = "public, max-age=3600"
    return build_catalog()


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
