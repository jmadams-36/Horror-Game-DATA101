from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from ..ecs import Registry
from ..ecs.components import Position
from ..input import InputState
from ..world.placements import Placements


@dataclass(slots=True)
class LightState:
    on: bool = False          # the player's flashlight
    ambient: bool = False     # the player stands in a lit room (the office)


class LightSystem:
    """F toggles the flashlight; the office is lit."""

    def __init__(self, registry: Registry, player: int, placements: Placements,
                 get_input: Callable[[], InputState], light: LightState) -> None:
        self._registry = registry
        self._player = player
        self._placements = placements
        self._get_input = get_input
        self._light = light

    def update(self, dt: float) -> None:
        if self._get_input().flashlight:
            self._light.on = not self._light.on
        pos = self._registry.get(self._player, Position)
        self._light.ambient = self._placements.in_office(pos.x, pos.y)
