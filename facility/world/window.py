"""The flat tile arrays the renderer and collision read: the chunks around a focus point.

The ray loop needs one flat array per tile property. Instead of flattening the whole level
(memory and load time grow with the map) or looking chunks up per ray step (slow), the
(2*radius+1)^2 chunks around the player are stitched into fixed-size arrays that are rebuilt
only when the player crosses a chunk border. Cost per frame is independent of level size.
"""
from __future__ import annotations

from array import array

from .level import Level
from .tiles import KIND_WALL


class ActiveWindow:
    ARRAYS = ("kind", "wall_tex", "floor_id", "height", "roof", "state")

    def __init__(self, level: Level, radius: int = 1) -> None:
        self._level = level
        self._radius = radius
        self._cs = level.chunk_size
        self.w = self.h = (2 * radius + 1) * self._cs
        n = self.w * self.h
        self.kind = array("b", [KIND_WALL]) * n
        self.wall_tex = array("B", [0]) * n
        self.floor_id = array("B", [0]) * n
        self.height = array("d", [0.0]) * n
        self.roof = array("B", [0]) * n
        self.state = array("H", [0]) * n
        self.door_open = array("d", [0.0]) * n      # written by the door system
        self.ox = self.oy = 0                        # world tile at window index 0
        self.center: tuple[int, int] | None = None   # chunk the window is centred on
        self._ring = self._ring_indexes()
        self._edge_tex = level.tiles.filler.wall_tex

    def _ring_indexes(self) -> list[int]:
        w, h = self.w, self.h
        ring = list(range(w)) + list(range((h - 1) * w, h * w))
        for y in range(1, h - 1):
            ring += (y * w, y * w + w - 1)
        return ring

    def center_on(self, x: float, y: float) -> bool:
        """Make the chunk containing world point (x, y) the middle of the window.
        Returns True if the window had to be rebuilt."""
        cs = self._cs
        center = (int(x // cs), int(y // cs))
        if center == self.center:
            return False
        self.center = center
        self._rebuild()
        return True

    def _rebuild(self) -> None:
        level, cs, w, r = self._level, self._cs, self.w, self._radius
        ccx, ccy = self.center
        self.ox, self.oy = (ccx - r) * cs, (ccy - r) * cs
        targets = [getattr(self, name) for name in self.ARRAYS]
        for j in range(2 * r + 1):
            for i in range(2 * r + 1):
                chunk = level.chunk(ccx - r + i, ccy - r + j) or level.filler_chunk
                sources = [getattr(chunk, name) for name in self.ARRAYS]
                for row in range(cs):
                    dst = (j * cs + row) * w + i * cs
                    src = row * cs
                    for target, source in zip(targets, sources):
                        target[dst:dst + cs] = source[src:src + cs]
        self.door_open[:] = array("d", [0.0]) * len(self.door_open)
        # Rays must always terminate inside the window: its outer ring is solid.
        kind, wall_tex, edge = self.kind, self.wall_tex, self._edge_tex
        for idx in self._ring:
            if kind[idx] != KIND_WALL:
                kind[idx] = KIND_WALL
                wall_tex[idx] = edge

    def chunks(self) -> list[tuple[int, int]]:
        """Chunk coordinates covered by the window that exist in the level."""
        if self.center is None:
            return []
        ccx, ccy = self.center
        r = self._radius
        return [(cx, cy) for cy in range(ccy - r, ccy + r + 1) for cx in range(ccx - r, ccx + r + 1)
                if self._level.has_chunk(cx, cy)]

    def contains(self, tx: int, ty: int) -> bool:
        return 0 <= tx - self.ox < self.w and 0 <= ty - self.oy < self.h

    def index(self, tx: int, ty: int) -> int:
        return (ty - self.oy) * self.w + (tx - self.ox)

    def bounds(self) -> tuple[int, int, int, int]:
        return self.ox, self.oy, self.ox + self.w, self.oy + self.h
