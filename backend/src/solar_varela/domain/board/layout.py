"""Board topology (GDD 10.3 open item, defined here).

Positions are compact strings so they hash, sort and serialize trivially:
- corridor tile: ``"x,y"`` (the Saguão is made of walkable tiles too);
- inside a room: ``"@<room_id>"``.

Layout (24 x 25), following the mockup:
    Biblioteca | Salão de Baile | Estufa Tropical
    Adega      | Saguão         | Observatório
    Sala de Música | Cozinha | Escritório | Galeria
Everything outside a room rectangle is corridor.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property

from solar_varela.domain.catalog import ROOMS_BY_ID

Pos = str

WIDTH = 24
HEIGHT = 25


@dataclass(frozen=True, slots=True)
class Rect:
    x: int
    y: int
    w: int
    h: int

    def contains(self, x: int, y: int) -> bool:
        return self.x <= x < self.x + self.w and self.y <= y < self.y + self.h


ROOM_RECTS: dict[str, Rect] = {
    "biblioteca": Rect(0, 0, 7, 6),
    "salao": Rect(9, 0, 6, 7),
    "estufa": Rect(17, 0, 7, 6),
    "adega": Rect(0, 9, 7, 7),
    "observatorio": Rect(17, 9, 7, 7),
    "musica": Rect(0, 18, 5, 7),
    "cozinha": Rect(6, 18, 5, 7),
    "escritorio": Rect(13, 18, 5, 7),
    "galeria": Rect(19, 18, 5, 7),
}

HALL_RECT = Rect(9, 9, 6, 7)

# Corridor tile -> room it opens into.
DOORS: tuple[tuple[str, int, int], ...] = (
    ("biblioteca", 7, 3),
    ("biblioteca", 3, 6),
    ("salao", 8, 4),
    ("salao", 15, 4),
    ("salao", 11, 7),
    ("salao", 12, 7),
    ("estufa", 16, 3),
    ("estufa", 20, 6),
    ("adega", 3, 8),
    ("adega", 7, 12),
    ("adega", 3, 16),
    ("observatorio", 20, 8),
    ("observatorio", 16, 12),
    ("observatorio", 20, 16),
    ("musica", 2, 17),
    ("musica", 5, 21),
    ("cozinha", 8, 17),
    ("escritorio", 15, 17),
    ("escritorio", 12, 21),
    ("galeria", 21, 17),
    ("galeria", 18, 21),
)

START_TILES: dict[str, tuple[int, int]] = {
    "S1": (7, 0),
    "S2": (16, 0),
    "S3": (23, 7),
    "S4": (18, 24),
    "S5": (5, 24),
    "S6": (0, 16),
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
                if neighbor in self.tiles:
                    graph[pos].add(neighbor)
        for room_id, doors in self.door_tiles.items():
            room = room_pos(room_id)
            graph.setdefault(room, set())
            for door in doors:
                graph[door].add(room)
                graph[room].add(door)
        return {pos: tuple(sorted(n)) for pos, n in graph.items()}

    def neighbors(self, pos: Pos) -> tuple[Pos, ...]:
        return self._neighbors.get(pos, ())

    def is_valid(self, pos: Pos) -> bool:
        return pos in self._neighbors

    def start_tile(self, start_id: str) -> Pos:
        return tile(*START_TILES[start_id])

    def secret_passage(self, room_id: str) -> str | None:
        return ROOMS_BY_ID[room_id].secret_passage_to


BOARD = Board()
