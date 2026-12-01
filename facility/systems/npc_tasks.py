from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Callable

from ..config import GameplayConfig
from ..ecs import Registry, SpatialGrid
from ..ecs.components import Door, Interactable, Position, Sprite
from ..ecs.slots import Npc
from ..events import EventBus, NpcSent
from ..world.level import Level
from ..world.pathfinding import find_path
from ..world.placements import NpcSpot, Placements
from ..world.tiles import KIND_WALL
from .dialogue import DialogueBox, DialogueSystem
from .objectives import TaskBoard

NPC_KIND = "npc"
IDLE, LEAVING, AWAY, WAITING, DEAD = "idle", "leaving", "away", "waiting", "dead"


def npc_art(name: str) -> str:
    return f"npc:{name}"


@dataclass
class _Record:
    spot: NpcSpot
    status: str = IDLE
    task: str = ""
    timer: float = 0.0
    leaving_for: float = 0.0
    path: list[tuple[float, float]] = field(default_factory=list)


class NpcTaskSystem:
    """The three colleagues: talk to one, send them on their next job, and 45 seconds later
    they are back at the door (`on_return`). What happens at the door is not decided here.
    Also the interaction handler for the "npc" kind."""

    def __init__(self, registry: Registry, spatial: SpatialGrid, bus: EventBus, level: Level,
                 placements: Placements, dialogue: DialogueSystem,
                 set_door: Callable[[int, int], None], cfg: GameplayConfig,
                 sprite_for: Callable[[str], Any]) -> None:
        self._registry = registry
        self._spatial = spatial
        self._bus = bus
        self._level = level
        self._placements = placements
        self._dialogue = dialogue
        self._set_door = set_door
        self._cfg = cfg
        self._sprite_for = sprite_for
        self.board: TaskBoard | None = None                  # set once the NPCs exist
        self.on_return: Callable[[int, str], None] = lambda npc, task_id: None
        #: True while nobody may be sent out: someone is at the door, or it is inside
        self.busy: Callable[[], bool] = lambda: False
        self._records: dict[int, _Record] = {}
        for spot in placements.npcs:
            npc = registry.create(Npc(spot.name))
            self._records[npc] = _Record(spot)
            self._appear(npc)
        self._office_door = next((e for e, d in registry.query(Door)
                                  if (d.tx, d.ty) == placements.office_door), None)

    # ---- questions
    @property
    def ids(self) -> list[int]:
        return list(self._records)

    def name(self, npc: int) -> str:
        return self._records[npc].spot.name

    def status(self, npc: int) -> str:
        return self._records[npc].status

    def living(self) -> list[int]:
        return [npc for npc, r in self._records.items() if r.status != DEAD]

    # ---- commands
    def send(self, npc: int) -> None:
        record = self._records[npc]
        remaining = self.board.remaining(npc)
        if record.status != IDLE or not remaining or self.busy():
            return
        record.task = remaining[0]
        record.timer = self._cfg.npc_task_seconds
        record.status = LEAVING
        record.leaving_for = 0.0
        record.path = self._path_to_door(npc)
        self.board.away[npc] = record.task
        self._open_office_door(1)
        self._bus.publish(NpcSent(npc, record.task))

    def come_home(self, npc: int) -> None:
        record = self._records[npc]
        record.status, record.task = IDLE, ""
        self.board.away.pop(npc, None)
        self._appear(npc)

    def send_back_out(self, npc: int) -> None:
        record = self._records[npc]
        record.status = AWAY
        record.timer = self._cfg.npc_task_seconds

    def kill(self, npc: int) -> None:
        self._vanish(npc)
        self._records[npc].status = DEAD

    # ---- interaction handler
    def prompt(self, actor: int, target: int) -> str:
        if self.busy():
            return "Not now"
        if self._records[target].status != IDLE:
            return ""
        return f"[E] talk to {self.name(target)}"

    def interact(self, actor: int, target: int, in_reach: list[int]) -> None:
        record = self._records[target]
        if record.status != IDLE or self.busy():
            return
        spot = record.spot
        remaining = self.board.remaining(target)

        def chosen(index: int) -> None:
            self._dialogue.close()
            if remaining and index == 0:
                self.send(target)

        if remaining:
            text, options = "What do you need?", [f"Go do: {remaining[0]}", "Never mind"]
        else:
            text, options = "That's everything on my list.", ["OK"]
        self._dialogue.open(DialogueBox(spot.name, npc_art(spot.name), text, options, chosen,
                                        anchor=(spot.x, spot.y)))

    # ---- system
    def update(self, dt: float) -> None:
        for npc, record in self._records.items():
            if record.status == LEAVING:
                self._walk(npc, record, dt)
            if record.status in (LEAVING, AWAY):
                record.timer -= dt
                if record.timer <= 0.0:
                    if record.status == LEAVING:
                        self._gone(npc, record)
                    record.status = WAITING
                    self.on_return(npc, record.task)

    # ---- helpers
    def _appear(self, npc: int) -> None:
        spot = self._records[npc].spot
        registry = self._registry
        registry.add(npc, Position(spot.x, spot.y, self._level.tile_at(int(spot.x), int(spot.y)).height))
        registry.add(npc, Sprite(self._sprite_for(npc_art(spot.name)), scale=0.9, z_offset=0.45))
        registry.add(npc, Interactable(NPC_KIND, reach=self._cfg.talk_reach))

    def _vanish(self, npc: int) -> None:
        for ctype in (Interactable, Sprite, Position):
            self._registry.remove(npc, ctype)

    def _path_to_door(self, npc: int) -> list[tuple[float, float]]:
        pos = self._registry.get(npc, Position)
        tile_at = self._level.tile_at
        tiles = find_path((int(pos.x), int(pos.y)), self._placements.office_door,
                          lambda x, y: tile_at(x, y).kind != KIND_WALL)
        return [(x + 0.5, y + 0.5) for x, y in (tiles or [])[1:]]

    def _walk(self, npc: int, record: _Record, dt: float) -> None:
        record.leaving_for += dt
        pos = self._registry.get(npc, Position)
        step = self._cfg.npc_walk_speed * dt
        while record.path and step > 0.0:
            tx, ty = record.path[0]
            dist = math.hypot(tx - pos.x, ty - pos.y)
            if dist <= step:
                pos.x, pos.y = tx, ty
                step -= dist
                record.path.pop(0)
            else:
                pos.x += (tx - pos.x) / dist * step
                pos.y += (ty - pos.y) / dist * step
                step = 0.0
        self._spatial.move(npc, pos.x, pos.y)
        if not record.path or record.leaving_for >= self._cfg.npc_leave_timeout:
            self._gone(npc, record)

    def _gone(self, npc: int, record: _Record) -> None:
        self._vanish(npc)
        record.status = AWAY
        record.path = []
        if not any(r.status == LEAVING for r in self._records.values()):
            self._open_office_door(0)

    def _open_office_door(self, target: int) -> None:
        if self._office_door is not None:
            self._set_door(self._office_door, target)
