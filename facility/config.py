"""Immutable settings. Everything that needs a setting receives one of these objects."""
from __future__ import annotations

import math
from dataclasses import dataclass, field


@dataclass(frozen=True)
class DisplayConfig:
    width: int = 960
    height: int = 600
    fps: int = 60
    scale: int = 2                 # screen pixels per ray (1 = sharpest, slowest)
    fov_deg: float = 66.0
    title: str = "Facility Raycaster 2.5D"

    @property
    def half(self) -> int:
        return self.height // 2

    @property
    def num_rays(self) -> int:
        return self.width // self.scale

    @property
    def fov(self) -> float:
        return math.radians(self.fov_deg)

    @property
    def plane_len(self) -> float:
        return math.tan(self.fov / 2)


@dataclass(frozen=True)
class MovementConfig:
    move_speed: float = 3.0        # tiles / second
    sprint_mult: float = 1.7
    rot_speed: float = 2.2         # radians / second (keyboard)
    mouse_sens: float = 0.0025     # radians / pixel
    radius: float = 0.2


@dataclass(frozen=True)
class WorldConfig:
    eye_h: float = 0.5             # eye height above the floor you stand on
    ceil_h: float = 1.4            # roof height; walls are this tall
    door_h: float = 0.95           # door opening height (a lintel fills the rest)
    max_step: float = 0.12         # tallest step you can walk up
    door_speed: float = 1.6        # door open/close speed (fraction / second)
    door_pass_open: float = 0.85   # a door this far open no longer blocks
    eye_follow: float = 12.0       # how quickly the eye follows the floor
    # The original game measures step height from the tile under the mover's centre only, so
    # after dropping off a ledge (the deck, the side of the stairs) the body still overlaps
    # the higher tile and every move is refused: the player is stuck for good. True measures
    # from the highest floor under the body instead, which lets you walk clear.
    ledge_escape: bool = False


@dataclass(frozen=True)
class RenderConfig:
    tex_size: int = 64
    shade_levels: int = 16
    max_dist: float = 16.0         # distance at which fog is darkest


@dataclass(frozen=True)
class GameplayConfig:
    """Every timing and chance of the game rules. Systems read these; none hard-code a number."""
    # NPC trips and the door
    npc_task_seconds: float = 45.0
    frightened_line_chance: float = 0.33   # a real NPC opens with the frightened line
    replace_base: float = 0.10             # chance a returning NPC is the imposter ...
    replace_per_task: float = 0.05         # ... plus this per NPC task already done ...
    replace_cap: float = 0.50              # ... up to this
    held_back_spacing: float = 10.0        # gap between NPCs held back behind the imposter
    knock_gap: float = 2.0                 # gap between ordinary visitors
    knock_repeat: float = 8.0              # the knock notice repeats this often
    npc_walk_speed: float = 2.5
    npc_leave_timeout: float = 6.0
    talk_reach: float = 2.5
    # the attack
    attack_seconds: float = 5.0
    attack_seconds_lost_per_entry: float = 1.0
    attack_min_seconds: float = 2.0
    attack_rounds: int = 6
    attack_spots: int = 3
    attack_spot_spread: float = 0.35       # tiles between neighbouring spots
    attack_hit_radius: float = 0.09        # tiles around a spot that count as a hit
    # machines
    machine_hits: int = 3
    machine_sweep_seconds: float = 0.9     # marker travel time across the bar
    machine_zone: float = 0.2              # zone width as a fraction of the bar
    # light
    dark_view_tiles: float = 2.0
    light_range_tiles: float = 10.0
    light_cone_deg: float = 40.0
    # roaming monster
    monster_patrol_mult: float = 0.5       # of the player's walking speed
    monster_chase_speed: float = 4.0       # tiles / second: between walk (3.0) and sprint (5.1)
    monster_sight_tiles: float = 10.0
    monster_catch_radius: float = 0.6
    # text
    typewriter_cps: float = 40.0
    notice_seconds: float = 4.0


@dataclass(frozen=True)
class GameConfig:
    display: DisplayConfig = field(default_factory=DisplayConfig)
    movement: MovementConfig = field(default_factory=MovementConfig)
    world: WorldConfig = field(default_factory=WorldConfig)
    render: RenderConfig = field(default_factory=RenderConfig)
    gameplay: GameplayConfig = field(default_factory=GameplayConfig)
    max_dt: float = 0.05
