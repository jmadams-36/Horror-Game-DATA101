"""Questions gameplay code asks about the world, without touching its storage directly."""
from __future__ import annotations

from ..config import WorldConfig
from .level import Level
from .tiles import KIND_DOOR, KIND_OPEN, KIND_WALL
from .window import ActiveWindow


class WorldQueries:
    def __init__(self, level: Level, window: ActiveWindow, world: WorldConfig) -> None:
        self._level = level
        self._window = window
        self._max_step = world.max_step
        self._door_pass = world.door_pass_open
        self._ledge_escape = world.ledge_escape

    def in_active_area(self, x: float, y: float) -> bool:
        """Collision and floor data only exist inside the active window."""
        return self._window.contains(int(x), int(y))

    def floor_height(self, x: float, y: float) -> float:
        win = self._window
        return win.height[(int(y) - win.oy) * win.w + int(x) - win.ox]

    def blocked(self, x: float, y: float, from_x: float, from_y: float, radius: float) -> bool:
        """True if a circle of `radius` at (x, y) hits a wall, a shut door, or a step too tall
        to climb from where the mover stands now (from_x, from_y)."""
        win = self._window
        w, h, ox, oy = win.w, win.h, win.ox, win.oy
        kind, height, door_open = win.kind, win.height, win.door_open
        cur_f = height[(int(from_y) - oy) * w + int(from_x) - ox]
        if self._ledge_escape:              # stand on the highest floor under the body
            for cx in (from_x - radius, from_x + radius):
                for cy in (from_y - radius, from_y + radius):
                    i = (int(cy) - oy) * w + int(cx) - ox
                    if kind[i] == KIND_OPEN and height[i] > cur_f:
                        cur_f = height[i]
        for cx in (x - radius, x + radius):
            for cy in (y - radius, y + radius):
                tx, ty = int(cx) - ox, int(cy) - oy
                if not (0 <= tx < w and 0 <= ty < h):
                    return True
                i = ty * w + tx
                k = kind[i]
                if k == KIND_WALL or (k == KIND_DOOR and door_open[i] < self._door_pass):
                    return True
                if height[i] - cur_f > self._max_step:      # can climb stairs, not sheer ledges
                    return True
        return False

    def reachable_tiles(self, tx: int, ty: int) -> set[tuple[int, int]]:
        """Flood fill of tiles walkable from (tx, ty). Doors count as passable; steps taller
        than max_step do not. Walks the whole connected area, so use it at load time."""
        level = self._level
        width, height, max_step = level.width, level.height, self._max_step
        tile_at = level.tile_at
        seen = {(tx, ty)}
        stack = [(tx, ty)]
        while stack:
            x, y = stack.pop()
            here = tile_at(x, y).height
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < width and 0 <= ny < height and (nx, ny) not in seen:
                    t = tile_at(nx, ny)
                    if t.kind == KIND_WALL or t.height - here > max_step:
                        continue
                    seen.add((nx, ny))
                    stack.append((nx, ny))
        return seen

    def line_of_sight(self, x0: float, y0: float, x1: float, y1: float) -> bool:
        """True if no wall or shut door lies on the straight line between two points
        (both must be inside the active window)."""
        win = self._window
        w, ox, oy = win.w, win.ox, win.oy
        kind, door_open = win.kind, win.door_open
        dx, dy = x1 - x0, y1 - y0
        tx, ty = int(x0), int(y0)
        end_x, end_y = int(x1), int(y1)
        ddx = abs(1.0 / dx) if dx else 1e30
        ddy = abs(1.0 / dy) if dy else 1e30
        step_x, side_x = (-1, (x0 - tx) * ddx) if dx < 0 else (1, (tx + 1.0 - x0) * ddx)
        step_y, side_y = (-1, (y0 - ty) * ddy) if dy < 0 else (1, (ty + 1.0 - y0) * ddy)
        for _ in range(win.w + win.h):
            if tx == end_x and ty == end_y:
                return True
            if side_x < side_y:
                side_x += ddx
                tx += step_x
            else:
                side_y += ddy
                ty += step_y
            if not win.contains(tx, ty):
                return False
            i = (ty - oy) * w + tx - ox
            k = kind[i]
            if k == KIND_WALL or (k == KIND_DOOR and door_open[i] < self._door_pass):
                return False
        return False
