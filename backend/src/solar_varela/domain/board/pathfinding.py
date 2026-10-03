"""Movement rules on the board graph (GDD 3.4).

- orthogonal steps, at most ``steps`` moves;
- tiles occupied by other pawns are blocked (rooms have no capacity);
- no tile is visited twice in one move;
- entering a room ends the move;
- a player who started inside a room cannot re-enter it in the same move.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Iterable, Sequence

from solar_varela.domain.board.layout import BOARD, Board, Pos, is_room


class PathFinder:
    def __init__(self, board: Board = BOARD) -> None:
        self._board = board

    def reachable(
        self, start: Pos, steps: int, blocked: Iterable[Pos]
    ) -> dict[Pos, tuple[Pos, ...]]:
        """Shortest path (excluding ``start``) to every destination reachable in ≤ steps."""
        blocked_set = set(blocked)
        paths: dict[Pos, tuple[Pos, ...]] = {}
        queue: deque[tuple[Pos, tuple[Pos, ...]]] = deque([(start, ())])
        visited = {start}
        while queue:
            current, path = queue.popleft()
            if len(path) == steps:
                continue
            if path and is_room(current):
                continue
            for neighbor in self._board.neighbors(current):
                if neighbor in visited or neighbor in blocked_set or neighbor == start:
                    continue
                visited.add(neighbor)
                new_path = (*path, neighbor)
                paths[neighbor] = new_path
                queue.append((neighbor, new_path))
        return paths

    def validate(
        self, start: Pos, path: Sequence[Pos], steps: int, blocked: Iterable[Pos]
    ) -> str | None:
        """Return an error code name if the path is invalid, else ``None``."""
        if not path:
            return "INVALID_PATH"
        if len(path) > steps:
            return "TOO_FAR"
        blocked_set = set(blocked)
        seen = {start}
        previous = start
        for index, pos in enumerate(path):
            if not self._board.is_valid(pos) or pos not in self._board.neighbors(previous):
                return "INVALID_PATH"
            if pos in seen:
                return "INVALID_PATH"
            if pos in blocked_set:
                return "BLOCKED"
            if is_room(pos) and index != len(path) - 1:
                return "INVALID_PATH"
            seen.add(pos)
            previous = pos
        return None

    def nearest_room(self, start: Pos) -> Pos:
        """Closest room ignoring blockers (used to park eliminated pawns)."""
        if is_room(start):
            return start
        queue: deque[Pos] = deque([start])
        visited = {start}
        while queue:
            current = queue.popleft()
            for neighbor in self._board.neighbors(current):
                if neighbor in visited:
                    continue
                if is_room(neighbor):
                    return neighbor
                visited.add(neighbor)
                queue.append(neighbor)
        raise ValueError(f"no room reachable from {start}")


PATHFINDER = PathFinder()
