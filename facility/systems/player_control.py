from __future__ import annotations

import math
from typing import Callable

from ..config import MovementConfig
from ..ecs import Registry
from ..ecs.components import Facing, MoveIntent, PlayerControl
from ..input import InputState


class PlayerControlSystem:
    """Input actions -> facing angle and a movement intent. Collision is not its concern."""

    def __init__(self, registry: Registry, get_input: Callable[[], InputState],
                 movement: MovementConfig) -> None:
        self._registry = registry
        self._get_input = get_input
        self._cfg = movement

    def update(self, dt: float) -> None:
        inp, cfg = self._get_input(), self._cfg
        tau = math.tau
        for _, _, facing, intent in self._registry.query(PlayerControl, Facing, MoveIntent):
            angle = (facing.angle + inp.mouse_dx * cfg.mouse_sens) % tau
            if inp.turn_left:
                angle = (angle - cfg.rot_speed * dt) % tau
            if inp.turn_right:
                angle = (angle + cfg.rot_speed * dt) % tau
            facing.angle = angle

            dirx, diry = math.cos(angle), math.sin(angle)
            speed = cfg.move_speed * (cfg.sprint_mult if inp.sprint else 1.0) * dt
            mx = my = 0.0
            if inp.forward:
                mx += dirx; my += diry
            if inp.back:
                mx -= dirx; my -= diry
            if inp.strafe_right:
                mx -= diry; my += dirx
            if inp.strafe_left:
                mx += diry; my -= dirx
            length = math.hypot(mx, my)
            if length:
                intent.dx, intent.dy = mx / length * speed, my / length * speed
            else:
                intent.dx = intent.dy = 0.0
