"""The game world without any drawing: entities, systems and the order they run in."""
from __future__ import annotations

import random
from typing import Any, Callable, Sequence

from .config import GameConfig
from .ecs import Registry, SpatialGrid
from .ecs.components import Position
from .events import EventBus
from .gameplay import install_gameplay
from .input import InputState
from .systems.doors import DOOR_KIND, DoorSystem
from .systems.interaction import InteractionSystem
from .systems.movement import MovementSystem
from .systems.pickups import PickupSystem, Progress
from .systems.player_control import PlayerControlSystem
from .systems.spawning import spawn_doors_for_chunk, spawn_pickups, spawn_player
from .systems.streaming import StreamingSystem
from .world.level import Level
from .world.queries import WorldQueries
from .world.window import ActiveWindow


class Simulation:
    def __init__(self, config: GameConfig, level: Level, pickup_sprites: Sequence[Any],
                 rng: random.Random, bus: EventBus | None = None,
                 sprite_for: Callable[[str], Any] = str,
                 gameplay_rng: random.Random | None = None) -> None:
        self.config = config
        self.bus = bus or EventBus()
        self.registry = Registry()
        self.spatial = SpatialGrid()
        self.registry.on_change(
            Position,
            added=lambda e, p: self.spatial.insert(e, p.x, p.y),
            removed=lambda e, p: self.spatial.remove(e))

        self.level = level
        self.window = ActiveWindow(self.level)
        self.queries = WorldQueries(self.level, self.window, config.world)
        self.progress = Progress(self.bus)
        self.input = InputState()
        self.time = 0.0

        registry, spatial, bus = self.registry, self.spatial, self.bus
        self.streaming = StreamingSystem(
            registry, self.window, bus,
            populate=lambda cx, cy: spawn_doors_for_chunk(registry, self.level, cx, cy))
        self.streaming.center_on(*self.level.spawn[:2])

        self.player = spawn_player(registry, self.level, config.world, config.movement)
        self.streaming.focus = self.player
        spawn_pickups(registry, self.level, self.queries, bus, pickup_sprites, rng)

        self.interaction = InteractionSystem(registry, spatial, self.player)
        self.doors = doors = DoorSystem(registry, spatial, self.window, bus, config.world, self.player)
        self.interaction.register(DOOR_KIND, doors)

        # Order matters: decide, move, re-centre the world, then react to the new position.
        self.systems = [
            PlayerControlSystem(registry, lambda: self.input, config.movement),
            MovementSystem(registry, spatial, self.queries, config.world),
            self.streaming,
            doors,
            PickupSystem(registry, spatial, bus, self.player),
        ]
        #: the game rules; None for a level without `entities` (a plain walkable level)
        self.gameplay = (install_gameplay(self, sprite_for, gameplay_rng or random.Random())
                         if level.entities else None)

    def add_system(self, system, before: type | None = None) -> None:
        """Extension point: slot a new system into the update order."""
        if before is None:
            self.systems.append(system)
            return
        index = next(i for i, s in enumerate(self.systems) if isinstance(s, before))
        self.systems.insert(index, system)

    def step(self, dt: float, input_state: InputState) -> None:
        if self.gameplay is not None and self.gameplay.objectives.state != "playing":
            return                               # won or lost: the world stands still
        self.input = input_state
        self.time += dt
        if input_state.interact:
            self.interaction.trigger()
        for system in self.systems:
            system.update(dt)
