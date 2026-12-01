"""Reads a level directory:  <dir>/level.json  and  <dir>/chunks/<cx>_<cy>.json"""
from __future__ import annotations

import json
import math
from pathlib import Path

from .level import Level, LevelError, PickupZone
from .tiles import Theme, TileError, TileRegistry

__all__ = ["load_level", "LevelError", "JsonChunkSource"]


class JsonChunkSource:
    def __init__(self, directory: Path) -> None:
        self._dir = Path(directory)

    def rows(self, cx: int, cy: int) -> list[str] | None:
        path = self._dir / f"{cx}_{cy}.json"
        if not path.exists():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))["rows"]
        except (json.JSONDecodeError, KeyError, TypeError) as err:
            raise LevelError(f"{path} is not a valid chunk file: {err}") from None


def load_level(directory: str | Path, validate: bool = True) -> Level:
    directory = Path(directory)
    meta_path = directory / "level.json"
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise LevelError(f"no level.json in {directory}") from None
    except json.JSONDecodeError as err:
        raise LevelError(f"{meta_path} is not valid JSON: {err}") from None
    try:
        theme = Theme(
            textures=meta["textures"],
            floors={n: (tuple(c) if c is not None else None) for n, c in meta["floors"].items()},
            roles=meta["roles"],
            roof_color=tuple(meta["roof_color"]),
        )
        tiles = TileRegistry.from_legend(meta["legend"], theme)
        width, height = meta["size"]
        spawn = meta["spawn"]
        level = Level(
            name=meta.get("name", directory.name),
            width=int(width), height=int(height),
            chunk_size=int(meta.get("chunk_size", 32)),
            tiles=tiles, theme=theme,
            spawn=(float(spawn["x"]), float(spawn["y"]), math.radians(spawn.get("angle_deg", 0.0))),
            zones=[PickupZone(tuple(z["rect"]), int(z["count"])) for z in meta.get("pickup_zones", [])],
            source=JsonChunkSource(directory / "chunks"),
            pickup_colors=[tuple(c) for c in meta.get("pickup_colors", [])] or None,
            entities=meta.get("entities", []),
            lighting=meta.get("lighting", "fog"),
        )
    except KeyError as missing:
        raise LevelError(f"{meta_path}: missing or unknown key {missing}") from None
    except TileError as err:
        raise LevelError(f"{meta_path}: {err}") from None
    if validate:
        _validate(level)
    return level


def _validate(level: Level) -> None:
    """Reads every chunk once. The ray loop relies on a solid border, so check it here
    rather than discovering it as an endless ray at runtime."""
    for cy in range(level.chunks_high):
        for cx in range(level.chunks_wide):
            level.chunk(cx, cy)
    for x in range(level.width):
        for y in (0, level.height - 1):
            if not level.tile_at(x, y).solid:
                raise LevelError(f"level border must be solid wall, but ({x}, {y}) is not")
    for y in range(level.height):
        for x in (0, level.width - 1):
            if not level.tile_at(x, y).solid:
                raise LevelError(f"level border must be solid wall, but ({x}, {y}) is not")
    sx, sy, _ = level.spawn
    if level.tile_at(int(sx), int(sy)).kind != 0:
        raise LevelError(f"spawn ({sx}, {sy}) is not on an open floor tile")
