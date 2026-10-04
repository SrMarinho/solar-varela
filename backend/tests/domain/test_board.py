from collections import deque

from solar_varela.domain.board.layout import BOARD, DOORS, HALL_RECT, ROOM_RECTS, tile


class TestBoardLayout:
    def test_rooms_share_one_size_like_their_art(self) -> None:
        # The room art is all drawn at one scale: a smaller room shows it.
        for room, rect in ROOM_RECTS.items():
            assert (rect.w, rect.h) == (7, 7), room
        assert (HALL_RECT.w, HALL_RECT.h) == (7, 7)

    def test_doors_touch_their_room(self) -> None:
        for room, x, y in DOORS:
            r = ROOM_RECTS[room]
            beside = x in (r.x - 1, r.x + r.w) and r.y <= y < r.y + r.h
            above_or_below = y in (r.y - 1, r.y + r.h) and r.x <= x < r.x + r.w
            assert beside or above_or_below, (room, x, y)
            assert tile(x, y) in BOARD.tiles

    def test_every_square_is_reachable(self) -> None:
        start = next(iter(BOARD.tiles))
        seen = {start}
        queue = deque([start])
        while queue:
            for neighbor in BOARD.neighbors(queue.popleft()):
                if neighbor not in seen:
                    seen.add(neighbor)
                    queue.append(neighbor)
        assert seen == set(BOARD.tiles) | {f"@{room}" for room in ROOM_RECTS}

    def test_hall_opens_only_north_and_south(self) -> None:
        crossings = {
            (pos, neighbor)
            for pos in BOARD.hall_tiles
            for neighbor in BOARD.neighbors(pos)
            if neighbor not in BOARD.hall_tiles
        }
        assert crossings == {(tile(12, 12), tile(12, 11)), (tile(12, 18), tile(12, 19))}
