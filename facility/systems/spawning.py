"""Creates entities from level data."""
from __future__ import annotations

import math
import random
from typing import Any, Sequence

from ..config import MovementConfig, WorldConfig
from ..ecs import Registry
from ..ecs.components import (Body, Door, Eye, Facing, Hover, Interactable, MoveIntent, Pickup,
                              PlayerControl, Position, Sprite)
from ..events import EventBus, PickupSpawned
from ..world.level import Level
from ..world.queries import WorldQueries
from ..world.tiles import KIND_DOOR, KIND_OPEN
from .doors import DOOR_KIND


def spawn_player(registry: Registry, level: Level, world: WorldConfig,
                 movement: MovementConfig) -> int:
    x, y, angle = level.spawn
    floor = level.tile_at(int(x), int(y)).height
    return registry.create(
        Position(x, y, floor), Facing(angle % math.tau), Body(movement.radius),
        Eye(world.eye_h + floor), MoveIntent(), PlayerControl())


def spawn_doors_for_chunk(registry: Registry, level: Level, cx: int, cy: int) -> list[int]:
    chunk = level.chunk(cx, cy)
    if chunk is None:
        return []
    cs = level.chunk_size
    doors = []
    for i, kind in enumerate(chunk.kind):
        if kind == KIND_DOOR:
            tx, ty = cx * cs + i % cs, cy * cs + i // cs
            doors.append(registry.create(
                Position(tx + 0.5, ty + 0.5, chunk.height[i]), Door(tx, ty), Interactable(DOOR_KIND)))
    return doors


def spawn_pickups(registry: Registry, level: Level, queries: WorldQueries, bus: EventBus,
                  sprites: Sequence[Any], phase_rng: random.Random, seed: int = 5,
                  min_spacing: float = 2.5) -> list[int]:
    """Scatters the level's pickup zones over tiles the player can actually reach."""
    rng = random.Random(seed)
    sx, sy, _ = level.spawn
    reachable = queries.reachable_tiles(int(sx), int(sy))
    placed_at: list[tuple[float, float]] = []
    created = []
    for zone in level.zones:
        x0, y0, x1, y1 = zone.rect
        candidates = []
        for (x, y) in reachable:
            if x0 <= x <= x1 and y0 <= y <= y1:
                tile = level.tile_at(x, y)
                if tile.kind == KIND_OPEN and tile.spawnable:
                    candidates.append((x, y))
        rng.shuffle(candidates)
        placed = 0
        for (x, y) in candidates:
            if placed == zone.count:
                break
            if all(math.hypot(x - ox + 0.5, y - oy + 0.5) > min_spacing for ox, oy in placed_at):
                sprite = rng.choice(sprites)
                entity = registry.create(
                    Position(x + 0.5, y + 0.5, level.tile_at(x, y).height),
                    Sprite(sprite), Hover(phase_rng.random() * math.tau), Pickup())
                placed_at.append((x + 0.5, y + 0.5))
                created.append(entity)
                bus.publish(PickupSpawned(entity))
                placed += 1
    return created
