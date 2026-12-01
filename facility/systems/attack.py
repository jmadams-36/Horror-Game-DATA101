from __future__ import annotations

import math
from typing import Any, Callable

from ..config import GameplayConfig
from ..ecs import Registry
from ..ecs.components import Door, Facing, Locked, Position, Sprite
from ..events import EventBus, GameLost, ImposterDismissed, Notice
from ..input import InputState
from ..world.placements import Placements
from .npc_tasks import npc_art

LOST_REASON = "It was never one of yours."


class AttackSystem:
    """You let it in. Hit its three glowing spots with the office handgun before the time
    runs out and it flees; fail and the game is over. It gets faster every time."""

    def __init__(self, registry: Registry, bus: EventBus, placements: Placements, player: int,
                 get_input: Callable[[], InputState], cfg: GameplayConfig,
                 sprite_for: Callable[[str], Any]) -> None:
        self._registry = registry
        self._bus = bus
        self._player = player
        self._get_input = get_input
        self._cfg = cfg
        self._sprite_for = sprite_for
        self._placements = placements
        self._office_door = next((e for e, d in registry.query(Door)
                                  if (d.tx, d.ty) == placements.office_door), None)
        self.active = False
        self.time_left = 0.0
        self.rounds_left = cfg.attack_rounds
        self.spots: list[tuple[float, float, bool]] = []     # world x, y, hit
        self.times_let_in = 0
        self.creature: int | None = None
        self._props: list[int] = []
        self._spot_entities: list[int] = []
        x0, y0, x1, y1 = placements.office_rect
        self._office_tiles = [(x + 0.5, y + 0.5) for x in range(x0, x1 + 1)
                              for y in range(y0, y1 + 1)]

    NEAR, FAR = 2.0, 3.5          # tiles from the player: far enough to see and aim at

    def _stand(self, me: Position, facing: float) -> tuple[float, float]:
        """Where it appears: an office tile 2-3.5 tiles from the player, as close to where
        they are looking as the room allows (turning to find it is part of the scare)."""
        def off_aim(tile):
            bearing = math.atan2(tile[1] - me.y, tile[0] - me.x)
            return abs((bearing - facing + math.pi) % math.tau - math.pi)
        dist = lambda t: math.hypot(t[0] - me.x, t[1] - me.y)
        ring = [t for t in self._office_tiles if self.NEAR <= dist(t) <= self.FAR]
        if ring:
            return min(ring, key=off_aim)
        return max(self._office_tiles, key=dist)

    def begin(self, visitor) -> None:
        cfg, registry = self._cfg, self._registry
        self.active = True
        self.time_left = max(cfg.attack_min_seconds,
                             cfg.attack_seconds - cfg.attack_seconds_lost_per_entry * self.times_let_in)
        self.times_let_in += 1
        self.rounds_left = cfg.attack_rounds

        me = registry.get(self._player, Position)
        cx, cy = self._stand(me, registry.get(self._player, Facing).angle)
        dist = math.hypot(cx - me.x, cy - me.y) or 1.0
        ux, uy = (cx - me.x) / dist, (cy - me.y) / dist      # from the player to the creature
        # You whip round to face it, and there is no getting out of the room.
        registry.get(self._player, Facing).angle = math.atan2(uy, ux) % math.tau
        if self._office_door is not None:
            registry.add(self._office_door, Locked("It is in here with you"))
        body = registry.create(Position(cx, cy),
                               Sprite(self._sprite_for(npc_art(visitor.name)), scale=0.9, z_offset=0.45))
        self.creature = registry.create(Position(cx + ux * 0.05, cy + uy * 0.05),   # behind it
                                        Sprite(self._sprite_for("creature"), scale=1.1, z_offset=0.85))
        self._props = [body, self.creature]
        self.spots, self._spot_entities = [], []
        middle = (cfg.attack_spots - 1) / 2
        for i in range(cfg.attack_spots):
            off = (i - middle) * cfg.attack_spot_spread
            sx, sy = cx - uy * off, cy + ux * off            # along the perpendicular
            self.spots.append((sx, sy, False))
            self._spot_entities.append(registry.create(
                Position(sx - ux * 0.05, sy - uy * 0.05),
                Sprite(self._sprite_for("spot"), scale=0.16, z_offset=0.95 - 0.12 * abs(i - middle))))
        self._bus.publish(Notice("IT IS INSIDE. Shoot the lights on it!"))

    def _fire(self) -> None:
        if self.rounds_left <= 0:
            return
        self.rounds_left -= 1
        registry = self._registry
        me = registry.get(self._player, Position)
        aim = registry.get(self._player, Facing).angle
        best, best_err = None, None
        for i, (sx, sy, hit) in enumerate(self.spots):
            if hit:
                continue
            dist = math.hypot(sx - me.x, sy - me.y)
            err = abs((math.atan2(sy - me.y, sx - me.x) - aim + math.pi) % math.tau - math.pi)
            if err <= math.atan2(self._cfg.attack_hit_radius, dist) and (best is None or err < best_err):
                best, best_err = i, err
        if best is not None:
            sx, sy, _ = self.spots[best]
            self.spots[best] = (sx, sy, True)
            registry.destroy(self._spot_entities[best])

    def _clear(self) -> None:
        if self._office_door is not None:
            self._registry.remove(self._office_door, Locked)
        for entity in self._props + self._spot_entities:
            self._registry.destroy(entity)
        self._props, self._spot_entities = [], []
        self.creature = None
        self.active = False

    def update(self, dt: float) -> None:
        if not self.active:
            return
        me = self._registry.get(self._player, Position)
        if self._get_input().fire and self._placements.in_office(me.x, me.y):
            self._fire()                             # the handgun never leaves the office
        if all(hit for _, _, hit in self.spots):
            self._clear()
            self._bus.publish(Notice("It flees into the dark."))
            self._bus.publish(ImposterDismissed("repelled"))
            return
        self.time_left -= dt
        if self.time_left <= 0.0 or self.rounds_left <= 0:
            self.active = False
            self._bus.publish(GameLost(LOST_REASON))
