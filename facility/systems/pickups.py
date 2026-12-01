from __future__ import annotations

import math

from ..ecs import Registry, SpatialGrid
from ..ecs.components import Pickup, Position
from ..events import AllPickupsCollected, EventBus, PickupCollected, PickupSpawned


class PickupSystem:
    """Collects pickups the actor touches."""

    MAX_REACH = 1.0

    def __init__(self, registry: Registry, spatial: SpatialGrid, bus: EventBus, actor: int) -> None:
        self._registry = registry
        self._spatial = spatial
        self._bus = bus
        self._actor = actor

    def update(self, dt: float) -> None:
        registry = self._registry
        me = registry.get(self._actor, Position)
        for e in self._spatial.in_radius(me.x, me.y, self.MAX_REACH):
            pickup = registry.try_get(e, Pickup)
            if pickup is None:
                continue
            pos = registry.get(e, Position)
            if (abs(pos.z - me.z) < pickup.z_tolerance
                    and math.hypot(pos.x - me.x, pos.y - me.y) < pickup.reach):
                registry.destroy(e)
                self._bus.publish(PickupCollected(e))


class Progress:
    """Counts pickups from events; the HUD and (later) the exit condition read it."""

    def __init__(self, bus: EventBus) -> None:
        self.total = 0
        self.collected = 0
        self._bus = bus
        bus.subscribe(PickupSpawned, self._spawned)
        bus.subscribe(PickupCollected, self._collected)

    @property
    def complete(self) -> bool:
        return self.collected == self.total

    def _spawned(self, _event: PickupSpawned) -> None:
        self.total += 1

    def _collected(self, _event: PickupCollected) -> None:
        self.collected += 1
        if self.complete:
            self._bus.publish(AllPickupsCollected())
