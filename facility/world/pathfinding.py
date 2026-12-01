"""Shortest tile route through whatever the caller says is passable."""
from __future__ import annotations

from collections import deque
from typing import Callable

Tile = tuple[int, int]


def find_path(start: Tile, goal: Tile, passable: Callable[[int, int], bool],
              limit: int = 20000) -> list[Tile] | None:
    """Tiles from start to goal inclusive (4-neighbour, breadth-first), or None if there is
    no route. `passable` is not asked about the start tile."""
    if start == goal:
        return [start]
    came: dict[Tile, Tile | None] = {start: None}
    queue = deque([start])
    while queue and len(came) < limit:
        x, y = queue.popleft()
        for nxt in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if nxt in came or not passable(*nxt):
                continue
            came[nxt] = (x, y)
            if nxt == goal:
                path = [nxt]
                while came[path[-1]] is not None:
                    path.append(came[path[-1]])
                return path[::-1]
            queue.append(nxt)
    return None


def reach_toward(start: Tile, target: tuple[float, float],
                 passable: Callable[[int, int], bool], limit: int = 20000) -> list[Tile]:
    """A route from start to the reachable tile nearest `target` (a world position). When
    the target itself can be reached this is the route to it; when it is sealed off, it is
    the route to the closest spot outside. Always at least [start]."""
    came: dict[Tile, Tile | None] = {start: None}
    queue = deque([start])
    tx, ty = target
    best, best_d = start, (start[0] + 0.5 - tx) ** 2 + (start[1] + 0.5 - ty) ** 2
    while queue and len(came) < limit:
        x, y = queue.popleft()
        for nxt in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if nxt in came or not passable(*nxt):
                continue
            came[nxt] = (x, y)
            d = (nxt[0] + 0.5 - tx) ** 2 + (nxt[1] + 0.5 - ty) ** 2
            if d < best_d:
                best, best_d = nxt, d
            queue.append(nxt)
    path = [best]
    while came[path[-1]] is not None:
        path.append(came[path[-1]])
    return path[::-1]
