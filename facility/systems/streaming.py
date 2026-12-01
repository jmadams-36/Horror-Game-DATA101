from __future__ import annotations

from typing import Callable

from ..ecs import Registry
from ..ecs.components import Position
from ..events import ChunkChanged, EventBus
from ..world.window import ActiveWindow


class StreamingSystem:
    """Keeps the active window centred on an entity and populates chunks the first time
    they come into range."""

    def __init__(self, registry: Registry, window: ActiveWindow, bus: EventBus,
                 populate: Callable[[int, int], None], focus: int | None = None) -> None:
        self._registry = registry
        self._window = window
        self._bus = bus
        self._populate = populate
        self._populated: set[tuple[int, int]] = set()
        self.focus = focus

    def center_on(self, x: float, y: float) -> None:
        if not self._window.center_on(x, y):
            return
        for chunk in self._window.chunks():
            if chunk not in self._populated:
                self._populated.add(chunk)
                self._populate(*chunk)
        self._bus.publish(ChunkChanged(*self._window.center))

    def update(self, dt: float) -> None:
        if self.focus is not None:
            pos = self._registry.get(self.focus, Position)
            self.center_on(pos.x, pos.y)
