from __future__ import annotations

from ..config import WorldConfig
from ..ecs import Registry, SpatialGrid
from ..ecs.components import Door, Locked, Position
from ..events import ChunkChanged, DoorToggled, EventBus
from ..world.window import ActiveWindow

DOOR_KIND = "door"


class DoorSystem:
    """Animates doors and mirrors their state into the window the renderer and collision
    read. Only doors that are actually moving cost anything per frame. Also the interaction
    handler for the "door" kind."""

    def __init__(self, registry: Registry, spatial: SpatialGrid, window: ActiveWindow,
                 bus: EventBus, world: WorldConfig, actor: int) -> None:
        self._registry = registry
        self._spatial = spatial
        self._window = window
        self._bus = bus
        self._speed = world.door_speed
        self._actor = actor
        self._by_tile: dict[tuple[int, int], int] = {}
        self._moving: set[int] = set()
        registry.on_change(Door, added=self._door_added, removed=self._door_removed)
        for e, door in registry.query(Door):
            self._door_added(e, door)
        bus.subscribe(ChunkChanged, self._resync)

    # ---- bookkeeping
    def _door_added(self, entity: int, door: Door) -> None:
        self._by_tile[(door.tx, door.ty)] = entity
        if door.open != door.target:
            self._moving.add(entity)
        self._write(door)

    def _door_removed(self, entity: int, door: Door) -> None:
        self._by_tile.pop((door.tx, door.ty), None)
        self._moving.discard(entity)

    def _write(self, door: Door) -> None:
        window = self._window
        if window.center is not None and window.contains(door.tx, door.ty):
            window.door_open[window.index(door.tx, door.ty)] = door.open

    def _resync(self, _event: ChunkChanged) -> None:
        """The window was rebuilt (its door column starts shut): copy door state back in."""
        registry = self._registry
        for e in self._spatial.in_rect(*self._window.bounds()):
            door = registry.try_get(e, Door)
            if door is not None:
                self._write(door)

    def _actor_tile(self) -> tuple[int, int]:
        pos = self._registry.get(self._actor, Position)
        return int(pos.x), int(pos.y)

    def set_target(self, entity: int, target: int) -> None:
        """Open (1) or close (0) a door from code. It will not close on the actor."""
        door = self._registry.get(entity, Door)
        if target == 0 and (door.tx, door.ty) == self._actor_tile():
            return
        if door.target != target:
            door.target = target
            self._moving.add(entity)
            self._bus.publish(DoorToggled(entity, target))

    # ---- interaction handler
    def prompt(self, actor: int, target: int) -> str:
        locked = self._registry.try_get(target, Locked)
        if locked is not None:
            return locked.reason
        word = "close" if self._registry.get(target, Door).target else "open"
        return f"[E] {word} door"

    def interact(self, actor: int, target: int, in_reach: list[int]) -> None:
        registry = self._registry
        if registry.has(target, Locked):
            return
        in_reach = [e for e in in_reach if not registry.has(e, Locked)]
        new_target = 0 if registry.get(target, Door).target else 1
        here = self._actor_tile()
        for e in in_reach:                       # double doors move together
            door = registry.get(e, Door)
            if new_target == 0 and (door.tx, door.ty) == here:
                continue                         # never close a door on yourself
            door.target = new_target
            self._moving.add(e)
            self._bus.publish(DoorToggled(e, new_target))

    # ---- system
    def update(self, dt: float) -> None:
        registry = self._registry
        standing_in = self._by_tile.get(self._actor_tile())
        if standing_in is not None:              # stay open while you stand in the doorway
            registry.get(standing_in, Door).target = 1
            self._moving.add(standing_in)
        if not self._moving:
            return
        step = self._speed * dt
        for e in tuple(self._moving):
            door = registry.get(e, Door)
            o, t = door.open, door.target
            if o < t:
                door.open = min(t, o + step)
            elif o > t:
                door.open = max(t, o - step)
            self._write(door)
            if door.open == t:
                self._moving.discard(e)
