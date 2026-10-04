"""Board topology (GDD 10.3 open item, defined here).

Positions are compact strings so they hash, sort and serialize trivially:
- corridor tile: ``"x,y"`` (the Saguão is made of walkable tiles too);
- inside a room: ``"@<room_id>"``.

Layout (23 x 26). Rooms are square like their art, and every door sits where the art
leaves an opening in the wall:
    Cozinha  | Salão de Baile | Observatório
             |                | Sala de Música
    Estufa   | Saguão         |
             |                | Biblioteca
    Adega    | Galeria        | Escritório
Everything outside a room rectangle is corridor.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property

from solar_varela.domain.catalog import ROOMS_BY_ID

Pos = str

WIDTH = 23
HEIGHT = 26


@dataclass(frozen=True, slots=True)
class Rect:
    x: int
    y: int
    w: int
    h: int

    def contains(self, x: int, y: int) -> bool:
        return self.x <= x < self.x + self.w and self.y <= y < self.y + self.h


ROOM_RECTS: dict[str, Rect] = {
    "cozinha": Rect(0, 0, 7, 7),
    "salao": Rect(9, 0, 7, 7),
    "observatorio": Rect(18, 0, 5, 5),
    "musica": Rect(18, 7, 5, 5),
    "estufa": Rect(0, 9, 7, 7),
    "biblioteca": Rect(18, 14, 5, 5),
    "adega": Rect(0, 19, 7, 7),
    "galeria": Rect(9, 19, 7, 7),
    "escritorio": Rect(18, 21, 5, 5),
}

HALL_RECT = Rect(9, 9, 7, 7)

# The hall is walkable but walled: corridor tiles that step into it, through the north
# and south openings of its art.
HALL_DOORS: tuple[tuple[int, int], ...] = ((12, 8), (12, 16))

# Corridor tile -> room it opens into.
DOORS: tuple[tuple[str, int, int], ...] = (
    ("cozinha", 3, 7),
    ("salao", 11, 7),
    ("salao", 13, 7),
    ("salao", 8, 3),
    ("salao", 16, 3),
    ("observatorio", 20, 5),
    ("estufa", 3, 8),
    ("estufa", 7, 12),
    ("musica", 17, 9),
    ("musica", 20, 12),
    ("biblioteca", 20, 13),
    ("biblioteca", 17, 16),
    ("adega", 3, 18),
    ("galeria", 11, 18),
    ("galeria", 13, 18),
    ("galeria", 16, 22),
    ("escritorio", 20, 20),
)

START_TILES: dict[str, tuple[int, int]] = {
    "S1": (8, 0),
    "S2": (16, 0),
    "S3": (22, 6),
    "S4": (16, 25),
    "S5": (8, 25),
    "S6": (0, 17),
}


def tile(x: int, y: int) -> Pos:
    return f"{x},{y}"


def room_pos(room_id: str) -> Pos:
    return f"@{room_id}"


def is_room(pos: Pos) -> bool:
    return pos.startswith("@")


def room_of(pos: Pos) -> str | None:
    return pos[1:] if is_room(pos) else None


def coords(pos: Pos) -> tuple[int, int]:
    x, y = pos.split(",")
    return int(x), int(y)


class Board:
    """Immutable graph of corridor tiles and rooms."""

    @cached_property
    def tiles(self) -> frozenset[Pos]:
        return frozenset(
            tile(x, y)
            for x in range(WIDTH)
            for y in range(HEIGHT)
            if not any(rect.contains(x, y) for rect in ROOM_RECTS.values())
        )

    @cached_property
    def hall_tiles(self) -> frozenset[Pos]:
        return frozenset(t for t in self.tiles if HALL_RECT.contains(*coords(t)))

    @cached_property
    def door_tiles(self) -> dict[str, tuple[Pos, ...]]:
        doors: dict[str, list[Pos]] = {}
        for room_id, x, y in DOORS:
            doors.setdefault(room_id, []).append(tile(x, y))
        return {room_id: tuple(tiles) for room_id, tiles in doors.items()}

    @cached_property
    def _neighbors(self) -> dict[Pos, tuple[Pos, ...]]:
        graph: dict[Pos, set[Pos]] = {pos: set() for pos in self.tiles}
        for pos in self.tiles:
            x, y = coords(pos)
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                neighbor = tile(nx, ny)
                if neighbor in self.tiles and self._open(x, y, nx, ny):
                    graph[pos].add(neighbor)
        for room_id, doors in self.door_tiles.items():
            room = room_pos(room_id)
            graph.setdefault(room, set())
            for door in doors:
                graph[door].add(room)
                graph[room].add(door)
        return {pos: tuple(sorted(n)) for pos, n in graph.items()}

    @staticmethod
    def _open(x: int, y: int, nx: int, ny: int) -> bool:
        """Steps across the hall wall only go through its doors."""
        if HALL_RECT.contains(x, y) == HALL_RECT.contains(nx, ny):
            return True
        outside = (nx, ny) if HALL_RECT.contains(x, y) else (x, y)
        return outside in HALL_DOORS

    def neighbors(self, pos: Pos) -> tuple[Pos, ...]:
        return self._neighbors.get(pos, ())

    def is_valid(self, pos: Pos) -> bool:
        return pos in self._neighbors

    def start_tile(self, start_id: str) -> Pos:
        return tile(*START_TILES[start_id])

    def secret_passage(self, room_id: str) -> str | None:
        return ROOMS_BY_ID[room_id].secret_passage_to


BOARD = Board()
