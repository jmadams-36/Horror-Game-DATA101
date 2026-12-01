from __future__ import annotations

from ..config import WorldConfig
from ..ecs import Registry, SpatialGrid
from ..ecs.components import Body, Eye, MoveIntent, Position
from ..world.queries import WorldQueries


class MovementSystem:
    """Applies movement intents against the world, then lets eyes follow the floor.

    Collision data exists only inside the active window, so movers outside it stay where
    they are until the window reaches them again. Anything that must make progress far from
    the player (an NPC away on a task) should be advanced by its own system in an abstract
    way, such as a timer or a position along a precomputed path, not by physical movement."""

    def __init__(self, registry: Registry, spatial: SpatialGrid, queries: WorldQueries,
                 world: WorldConfig) -> None:
        self._registry = registry
        self._spatial = spatial
        self._queries = queries
        self._world = world

    def update(self, dt: float) -> None:
        blocked = self._queries.blocked
        floor_height = self._queries.floor_height
        registry = self._registry
        in_active_area = self._queries.in_active_area
        for e, pos, intent, body in registry.query(Position, MoveIntent, Body):
            if not in_active_area(pos.x, pos.y):
                continue
            dx, dy = intent.dx, intent.dy
            if dx or dy:
                # Axis-separated checks give wall sliding for free.
                if not blocked(pos.x + dx, pos.y, pos.x, pos.y, body.radius):
                    pos.x += dx
                if not blocked(pos.x, pos.y + dy, pos.x, pos.y, body.radius):
                    pos.y += dy
                self._spatial.move(e, pos.x, pos.y)
            pos.z = floor_height(pos.x, pos.y)
            eye = registry.try_get(e, Eye)
            if eye is not None:
                target = self._world.eye_h + pos.z
                eye.height += (target - eye.height) * min(1.0, self._world.eye_follow * dt)
