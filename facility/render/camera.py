from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Camera:
    x: float
    y: float
    eye: float            # absolute eye height
    angle: float
    dir_x: float
    dir_y: float
    plane_x: float        # camera plane; its length sets the field of view
    plane_y: float

    @classmethod
    def looking(cls, x: float, y: float, eye: float, angle: float, plane_len: float) -> "Camera":
        c, s = math.cos(angle), math.sin(angle)
        return cls(x, y, eye, angle, c, s, -s * plane_len, c * plane_len)
