from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Any, Callable

from ..config import GameplayConfig
from ..ecs import Registry
from ..ecs.components import Interactable, Position, Sprite
from ..events import EventBus, NoiseMade, Notice
from ..world.placements import Placements
from .objectives import INVENTORY, TaskBoard, machine_task

MACHINE_KIND = "machine"
CHECKLIST_KIND = "checklist"


@dataclass
class Attempt:
    """One go at a machine: a marker sweeps a bar; press E while it is inside the zone."""
    machine: int
    marker: float = 0.0        # 0..1 along the bar
    direction: int = 1
    zone_start: float = 0.0    # the zone is [zone_start, zone_start + machine_zone]
    hits: int = 0


class MachineSystem:
    """The player's own jobs: five machines (a timing check) and the inventory checklist.
    Interaction handler for both kinds."""

    def __init__(self, registry: Registry, bus: EventBus, board: TaskBoard,
                 placements: Placements, player: int, cfg: GameplayConfig,
                 rng: random.Random, sprite_for: Callable[[str], Any]) -> None:
        self._registry = registry
        self._bus = bus
        self._board = board
        self._player = player
        self._cfg = cfg
        self.rng = rng
        self.attempt: Attempt | None = None
        self._task: dict[int, str] = {}
        for spot in placements.machines:
            entity = registry.create(Position(spot.x, spot.y),
                                     Sprite(sprite_for("machine"), scale=0.85, z_offset=0.42),
                                     Interactable(MACHINE_KIND))
            self._task[entity] = machine_task(spot.id)
        x, y = placements.checklist
        self._checklist = registry.create(Position(x, y),
                                          Sprite(sprite_for("checklist"), scale=0.5, z_offset=0.5),
                                          Interactable(CHECKLIST_KIND))

    def fixed(self, machine: int) -> bool:
        return self._task[machine] in self._board.done

    # ---- interaction handler
    def prompt(self, actor: int, target: int) -> str:
        if target == self._checklist:
            return "Inventory checked" if INVENTORY in self._board.done else "[E] check inventory"
        if self.fixed(target):
            return "Machine running"
        if self.attempt is not None and self.attempt.machine == target:
            return "[E] press"
        return "[E] fix machine"

    def interact(self, actor: int, target: int, in_reach: list[int]) -> None:
        if target == self._checklist:
            self._board.complete(INVENTORY)
        elif self.fixed(target):
            return
        elif self.attempt is not None and self.attempt.machine == target:
            self._press()
        else:
            self.attempt = Attempt(target, zone_start=self._new_zone())

    def _new_zone(self) -> float:
        return self.rng.uniform(0.0, 1.0 - self._cfg.machine_zone)

    def _press(self) -> None:
        attempt, cfg = self.attempt, self._cfg
        if attempt.zone_start <= attempt.marker <= attempt.zone_start + cfg.machine_zone:
            attempt.hits += 1
            if attempt.hits >= cfg.machine_hits:
                self.attempt = None
                self._board.complete(self._task[attempt.machine])
            else:
                attempt.zone_start = self._new_zone()
            return
        self.attempt = None
        pos = self._registry.get(attempt.machine, Position)
        self._bus.publish(Notice("The machine shrieks."))
        self._bus.publish(NoiseMade(pos.x, pos.y))

    # ---- system
    def update(self, dt: float) -> None:
        attempt = self.attempt
        if attempt is None:
            return
        me = self._registry.get(self._player, Position)
        it = self._registry.get(attempt.machine, Position)
        if math.hypot(me.x - it.x, me.y - it.y) > self._registry.get(attempt.machine, Interactable).reach:
            self.attempt = None                      # walked off: no harm done
            return
        attempt.marker += attempt.direction * dt / self._cfg.machine_sweep_seconds
        if attempt.marker >= 1.0:
            attempt.marker, attempt.direction = 2.0 - attempt.marker, -1
        elif attempt.marker <= 0.0:
            attempt.marker, attempt.direction = -attempt.marker, 1
