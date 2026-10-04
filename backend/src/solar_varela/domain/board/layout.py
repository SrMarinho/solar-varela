"""Board topology (GDD 10.3 open item, defined here).

Positions are compact strings so they hash, sort and serialize trivially:
- corridor tile: ``"x,y"`` (the Saguão is made of walkable tiles too);
- inside a room: ``"@<room_id>"``.

Layout (25 x 32). Every room is the same 7 x 7 square as its art, and every door sits
where the art leaves an opening in the wall (the middle of a side):
    Cozinha  | Salão de Baile | Observatório
             |                | Sala de Música
    Estufa   | Saguão         |
             |                | Biblioteca
    Adega    | Galeria        | Escritório
The east column stacks four rooms, which sets the height: one corridor row under the
Observatório and over the Escritório, two between Música and Biblioteca so their facing
doors stay apart. The west and middle columns keep their tighter spacing on rows 3-28
(``MAIN_ROWS``), so the east column sticks out of the board above and below them.
Everything else outside a room rectangle is corridor.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property

from solar_varela.domain.catalog import ROOMS_BY_ID

Pos = str

WIDTH = 25
HEIGHT = 32

# Rows of the main body of the manor; only the east column (x >= EAST_X) goes beyond.
MAIN_ROWS = range(3, 29)
EAST_X = 18


@dataclass(frozen=True, slots=True)
class Rect:
    x: int
    y: int
    w: int
    h: int

    def contains(self, x: int, y: int) -> bool:
        return self.x <= x < self.x + self.w and self.y <= y < self.y + self.h


ROOM_RECTS: dict[str, Rect] = {
    "cozinha": Rect(0, 3, 7, 7),
    "salao": Rect(9, 3, 7, 7),
    "observatorio": Rect(18, 0, 7, 7),
    "musica": Rect(18, 8, 7, 7),
    "estufa": Rect(0, 12, 7, 7),
    "biblioteca": Rect(18, 17, 7, 7),
    "adega": Rect(0, 22, 7, 7),
    "galeria": Rect(9, 22, 7, 7),
    "escritorio": Rect(18, 25, 7, 7),
}

HALL_RECT = Rect(9, 12, 7, 7)

# The hall is walkable but walled: corridor tiles that step into it, through the north
# and south openings of its art.
HALL_DOORS: tuple[tuple[int, int], ...] = ((12, 11), (12, 19))

# Corridor tile -> room it opens into.
DOORS: tuple[tuple[str, int, int], ...] = (
    ("cozinha", 3, 10),
    ("salao", 11, 10),
    ("salao", 13, 10),
    ("salao", 8, 6),
    ("salao", 16, 6),
    ("observatorio", 21, 7),
    ("estufa", 3, 11),
    ("estufa", 7, 15),
    ("musica", 17, 11),
    ("musica", 21, 15),
    ("biblioteca", 21, 16),
    ("biblioteca", 17, 20),
    ("adega", 3, 21),
    ("galeria", 11, 21),
    ("galeria", 13, 21),
    ("galeria", 16, 25),
    ("escritorio", 21, 24),
)

START_TILES: dict[str, tuple[int, int]] = {
    "S1": (8, 3),
    "S2": (16, 3),
    "S3": (24, 7),
    "S4": (16, 28),
    "S5": (8, 28),
    "S6": (0, 20),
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
            if (x >= EAST_X or y in MAIN_ROWS)
            and not any(rect.contains(x, y) for rect in ROOM_RECTS.values())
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
