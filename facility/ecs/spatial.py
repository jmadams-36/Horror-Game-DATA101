"""Uniform grid index so "what is near here" never scans every entity."""
from __future__ import annotations

from collections import defaultdict


class SpatialGrid:
    def __init__(self, cell: float = 4.0) -> None:
        self._cell = cell
        self._cells: dict[tuple[int, int], set[int]] = defaultdict(set)
        self._where: dict[int, tuple[tuple[int, int], float, float]] = {}

    def _key(self, x: float, y: float) -> tuple[int, int]:
        return int(x // self._cell), int(y // self._cell)

    def insert(self, entity: int, x: float, y: float) -> None:
        self.remove(entity)
        key = self._key(x, y)
        self._cells[key].add(entity)
        self._where[entity] = (key, x, y)

    def move(self, entity: int, x: float, y: float) -> None:
        old = self._where.get(entity)
        key = self._key(x, y)
        if old is None or old[0] != key:
            if old is not None:
                self._discard(old[0], entity)
            self._cells[key].add(entity)
        self._where[entity] = (key, x, y)

    def remove(self, entity: int) -> None:
        old = self._where.pop(entity, None)
        if old is not None:
            self._discard(old[0], entity)

    def _discard(self, key: tuple[int, int], entity: int) -> None:
        bucket = self._cells.get(key)
        if bucket is not None:
            bucket.discard(entity)
            if not bucket:
                del self._cells[key]

    def __contains__(self, entity: int) -> bool:
        return entity in self._where

    def __len__(self) -> int:
        return len(self._where)

    def in_rect(self, x0: float, y0: float, x1: float, y1: float) -> list[int]:
        """Entities with x0 <= x < x1 and y0 <= y < y1, ascending."""
        kx0, ky0 = self._key(x0, y0)
        kx1, ky1 = self._key(x1, y1)
        where = self._where
        cells = self._cells
        found = []
        for ky in range(ky0, ky1 + 1):
            for kx in range(kx0, kx1 + 1):
                bucket = cells.get((kx, ky))
                if bucket:
                    for e in bucket:
                        _, x, y = where[e]
                        if x0 <= x < x1 and y0 <= y < y1:
                            found.append(e)
        found.sort()
        return found

    def in_radius(self, x: float, y: float, r: float) -> list[int]:
        """Entities within distance r (inclusive), ascending."""
        kx0, ky0 = self._key(x - r, y - r)
        kx1, ky1 = self._key(x + r, y + r)
        where = self._where
        cells = self._cells
        r2 = r * r
        found = []
        for ky in range(ky0, ky1 + 1):
            for kx in range(kx0, kx1 + 1):
                bucket = cells.get((kx, ky))
                if bucket:
                    for e in bucket:
                        _, ex, ey = where[e]
                        if (ex - x) ** 2 + (ey - y) ** 2 <= r2:
                            found.append(e)
        found.sort()
        return found
