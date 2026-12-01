"""A level is a grid of fixed-size chunks loaded on demand from a ChunkSource."""
from __future__ import annotations

from array import array
from collections import OrderedDict
from dataclasses import dataclass
from typing import Protocol

from .tiles import Theme, TileDef, TileRegistry


class LevelError(ValueError):
    pass


class ChunkSource(Protocol):
    def rows(self, cx: int, cy: int) -> list[str] | None:
        """Tile rows of chunk (cx, cy), or None if the chunk is not stored."""


@dataclass(frozen=True)
class PickupZone:
    rect: tuple[int, int, int, int]      # x0, y0, x1, y1 inclusive, in tiles
    count: int


class Chunk:
    """Per-tile data of one chunk as flat typed arrays (row-major, size * size entries)."""

    __slots__ = ("size", "kind", "wall_tex", "floor_id", "height", "roof", "state", "tile")

    def __init__(self, size: int, tiles: TileRegistry, rows: list[str] | None = None) -> None:
        n = size * size
        filler = tiles.filler
        self.size = size
        self.kind = array("b", [filler.kind]) * n
        self.wall_tex = array("B", [filler.wall_tex]) * n
        self.floor_id = array("B", [0]) * n
        self.height = array("d", [0.0]) * n          # doubles: heights feed pixel-exact maths
        self.roof = array("B", [0]) * n
        self.state = array("H", [0]) * n
        self.tile = array("B", [0]) * n               # TileRegistry index
        for y, row in enumerate(rows or ()):
            base = y * size
            for x, char in enumerate(row):
                d = tiles.by_char(char)
                i = base + x
                self.kind[i] = d.kind
                self.wall_tex[i] = d.wall_tex
                self.floor_id[i] = d.floor_id
                self.height[i] = d.height
                self.roof[i] = d.roof
                self.state[i] = d.state
                self.tile[i] = tiles.index_of(char)


class Level:
    def __init__(self, name: str, width: int, height: int, chunk_size: int, tiles: TileRegistry,
                 theme: Theme, spawn: tuple[float, float, float], zones: list[PickupZone],
                 source: ChunkSource, cache_chunks: int = 64,
                 pickup_colors: list[tuple] | None = None,
                 entities: list[dict] | None = None, lighting: str = "fog") -> None:
        self.name = name
        self.width = width
        self.height = height
        self.chunk_size = chunk_size
        self.tiles = tiles
        self.theme = theme
        self.spawn = spawn
        self.zones = zones
        self.pickup_colors = pickup_colors or [(255, 200, 60)]
        self.entities = list(entities or [])      # placed things; see world/placements.py
        self.lighting = lighting                  # "fog" | "dark"
        self.chunks_wide = -(-width // chunk_size)
        self.chunks_high = -(-height // chunk_size)
        self._source = source
        self._cache: OrderedDict[tuple[int, int], Chunk] = OrderedDict()
        self._cache_chunks = cache_chunks
        self._filler_chunk = Chunk(chunk_size, tiles)

    @property
    def filler_chunk(self) -> Chunk:
        """A chunk of solid filler, standing in for everything outside the level."""
        return self._filler_chunk

    def chunk_extent(self, cx: int, cy: int) -> tuple[int, int]:
        """(columns, rows) of chunk (cx, cy) that lie inside the level."""
        cs = self.chunk_size
        return min(cs, self.width - cx * cs), min(cs, self.height - cy * cs)

    def has_chunk(self, cx: int, cy: int) -> bool:
        return 0 <= cx < self.chunks_wide and 0 <= cy < self.chunks_high

    def chunk(self, cx: int, cy: int) -> Chunk | None:
        """The chunk at chunk coordinates (cx, cy); None outside the level. Loaded lazily and
        kept in a small least-recently-used cache so memory does not grow with level size."""
        if not self.has_chunk(cx, cy):
            return None
        key = (cx, cy)
        cache = self._cache
        chunk = cache.get(key)
        if chunk is not None:
            cache.move_to_end(key)
            return chunk
        chunk = Chunk(self.chunk_size, self.tiles, self._checked_rows(cx, cy))
        cache[key] = chunk
        if len(cache) > self._cache_chunks:
            cache.popitem(last=False)
        return chunk

    def _checked_rows(self, cx: int, cy: int) -> list[str]:
        rows = self._source.rows(cx, cy)
        where = f"chunk {cx}_{cy} of level {self.name!r}"
        if rows is None:
            raise LevelError(f"{where} is missing")
        cols, count = self.chunk_extent(cx, cy)
        if len(rows) != count:
            raise LevelError(f"{where} has {len(rows)} rows, expected {count}")
        for y, row in enumerate(rows):
            if len(row) != cols:
                raise LevelError(f"{where}: row {y} has length {len(row)}, expected {cols}")
            for x, char in enumerate(row):
                if char not in self.tiles:
                    raise LevelError(f"{where}: unknown tile {char!r} at column {x}, row {y} "
                                     f"(add it to the legend in level.json)")
        return rows

    def tile_at(self, x: int, y: int) -> TileDef:
        if not (0 <= x < self.width and 0 <= y < self.height):
            return self.tiles.filler
        cs = self.chunk_size
        chunk = self.chunk(x // cs, y // cs)
        return self.tiles.by_index(chunk.tile[(y % cs) * cs + x % cs])
