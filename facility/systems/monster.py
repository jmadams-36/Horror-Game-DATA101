from __future__ import annotations

import math
import random
from typing import Any, Callable

from ..config import GameplayConfig
from ..ecs import Registry, SpatialGrid
from ..ecs.components import BeamOnly, Position, Sprite
from ..events import EventBus, GameLost, ImposterArrived, ImposterDismissed, NoiseMade
from ..world.level import Level
from ..world.pathfinding import reach_toward
from ..world.placements import Placements
from ..world.queries import WorldQueries
from ..world.tiles import KIND_DOOR, KIND_WALL
from ..world.window import ActiveWindow
from .light import LightState
from .npc_tasks import npc_art

PATROL, CHASE, INVESTIGATE, ABSENT = "patrol", "chase", "investigate", "absent"
CAUGHT_REASON = "It caught you in the dark."


class MonsterSystem:
    """The thing in the hallways. It walks between waypoints, comes for a lit flashlight it
    can see, checks out noises, and never enters the office by itself. While it is posing at
    the office door it is not in the halls at all."""

    def __init__(self, registry: Registry, spatial: SpatialGrid, bus: EventBus,
                 queries: WorldQueries, window: ActiveWindow, level: Level,
                 placements: Placements, player: int, light: LightState,
                 cfg: GameplayConfig, walk_speed: float, door_pass_open: float,
                 rng: random.Random, sprite_for: Callable[[str], Any],
                 name_of: Callable[[int], str]) -> None:
        self._registry = registry
        self._spatial = spatial
        self._bus = bus
        self._queries = queries
        self._window = window
        self._level = level
        self._placements = placements
        self._player = player
        self._light = light
        self._cfg = cfg
        self._patrol_speed = walk_speed * cfg.monster_patrol_mult
        self._door_pass = door_pass_open
        self.rng = rng
        self._sprite_for = sprite_for
        self._name_of = name_of

        self.state = PATROL
        self.goal: tuple[float, float] | None = None
        self._path: list[tuple[int, int]] = []
        first = placements.npcs[0].name if placements.npcs else ""
        self.body = registry.create(Sprite(sprite_for(npc_art(first)), scale=0.9, z_offset=0.45))
        self.creature = registry.create(Sprite(sprite_for("creature"), scale=1.1, z_offset=0.85),
                                        BeamOnly())
        self.teleport(*self._waypoint(max))
        bus.subscribe(NoiseMade, self._heard)
        bus.subscribe(ImposterArrived, self._leave_the_halls)
        bus.subscribe(ImposterDismissed, self._return_to_the_halls)

    # ---- where it may walk
    def passable(self, tx: int, ty: int) -> bool:
        tile = self._level.tile_at(tx, ty)
        if tile.kind == KIND_WALL or self._placements.in_office(tx, ty):
            return False
        if tile.kind == KIND_DOOR:
            if (tx, ty) == self._placements.office_door or not self._window.contains(tx, ty):
                return False
            return self._window.door_open[self._window.index(tx, ty)] >= self._door_pass
        return True

    def _waypoint(self, pick) -> tuple[float, float]:
        dx, dy = self._placements.office_door
        return pick(self._placements.waypoints,
                    key=lambda w: math.hypot(w[0] - dx - 0.5, w[1] - dy - 0.5))

    # ---- being moved from outside
    def teleport(self, x: float, y: float) -> None:
        """Put it at (x, y), patrolling. Used when it returns to the halls (and by tests)."""
        for entity in (self.body, self.creature):
            self._registry.add(entity, Position(x, y))
        self.state, self.goal, self._path = PATROL, None, []

    def _leave_the_halls(self, event: ImposterArrived) -> None:
        for entity in (self.body, self.creature):
            self._registry.remove(entity, Position)
        self.state, self.goal, self._path = ABSENT, None, []
        if event.npc:
            self._registry.get(self.body, Sprite).surface = self._sprite_for(
                npc_art(self._name_of(event.npc)))

    def _return_to_the_halls(self, event: ImposterDismissed) -> None:
        # Sent away: it is still close. Shot at: it runs as far as it can.
        self.teleport(*self._waypoint(min if event.how == "sent_away" else max))

    def _heard(self, event: NoiseMade) -> None:
        if self.state in (PATROL, INVESTIGATE):
            self._head_for((event.x, event.y), INVESTIGATE)

    # ---- moving
    def _head_for(self, target: tuple[float, float], state: str) -> None:
        pos = self._registry.get(self.body, Position)
        self._path = reach_toward((int(pos.x), int(pos.y)), target, self.passable)[1:]
        self.state, self.goal = state, target

    def _new_patrol_leg(self) -> None:
        pos = self._registry.get(self.body, Position)
        options = [w for w in self._placements.waypoints
                   if (int(w[0]), int(w[1])) != (int(pos.x), int(pos.y))]
        self._head_for(self.rng.choice(options), PATROL)

    def _follow_path(self, distance: float) -> None:
        pos = self._registry.get(self.body, Position)
        while self._path and distance > 0.0:
            tx, ty = self._path[0]
            if not self.passable(tx, ty):            # a door shut in its face: think again
                self._path = []
                return
            gx, gy = tx + 0.5, ty + 0.5
            if len(self._path) == 1 and self.goal is not None \
                    and (int(self.goal[0]), int(self.goal[1])) == (tx, ty):
                gx, gy = self.goal                   # finish exactly on the goal
            gap = math.hypot(gx - pos.x, gy - pos.y)
            if gap <= distance:
                pos.x, pos.y = gx, gy
                distance -= gap
                self._path.pop(0)
            else:
                pos.x += (gx - pos.x) / gap * distance
                pos.y += (gy - pos.y) / gap * distance
                distance = 0.0

    def _run_at(self, x: float, y: float, distance: float) -> None:
        pos = self._registry.get(self.body, Position)
        gap = math.hypot(x - pos.x, y - pos.y)
        if gap < 1e-6:
            return
        step = min(distance, gap)
        nx, ny = pos.x + (x - pos.x) / gap * step, pos.y + (y - pos.y) / gap * step
        if self.passable(int(nx), int(ny)):
            pos.x, pos.y = nx, ny

    def _sees(self, me: Position, you: Position) -> bool:
        return (self._light.on
                and math.hypot(you.x - me.x, you.y - me.y) <= self._cfg.monster_sight_tiles
                and self._queries.line_of_sight(me.x, me.y, you.x, you.y))

    # ---- system
    def update(self, dt: float) -> None:
        if self.state == ABSENT:
            return
        registry, cfg = self._registry, self._cfg
        me = registry.get(self.body, Position)
        you = registry.get(self._player, Position)

        if self._sees(me, you):
            self.state, self.goal, self._path = CHASE, (you.x, you.y), []
            self._run_at(you.x, you.y, cfg.monster_chase_speed * dt)
        else:
            if self.state == CHASE:                  # lost you: go and look where you were
                self._head_for(self.goal, INVESTIGATE)
            if not self._path:
                self._new_patrol_leg()               # arrived, blocked, or nothing to do
            speed = cfg.monster_chase_speed if self.state == INVESTIGATE else self._patrol_speed
            self._follow_path(speed * dt)

        self._spatial.move(self.body, me.x, me.y)
        lure = registry.get(self.creature, Position)
        lure.x, lure.y = me.x, me.y
        self._spatial.move(self.creature, me.x, me.y)

        if (math.hypot(you.x - me.x, you.y - me.y) < cfg.monster_catch_radius
                and not self._placements.in_office(you.x, you.y)):
            self._bus.publish(GameLost(CAUGHT_REASON))
