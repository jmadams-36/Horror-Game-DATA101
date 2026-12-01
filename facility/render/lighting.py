"""How brightness falls off with distance. Swap this object to change the lighting model
(for example a flashlight cone) without touching the ray loop."""
from __future__ import annotations

import math
from dataclasses import dataclass

from ..config import GameplayConfig


class DistanceFog:
    def __init__(self, shade_levels: int, max_dist: float) -> None:
        self.shade_levels = shade_levels
        self.max_dist = max_dist
        self.level_scale = shade_levels / max_dist      # distance -> pre-shaded texture level
        self.bands = None                               # one brightness for every column

    def column_bands(self, num_rays: int) -> None:
        return None

    def in_beam(self, ray: int, depth: float) -> bool:
        return True

    def texture_factor(self, level: int, side: int) -> float:
        f = 1.0 - (level / self.shade_levels) * 0.93
        if side == 1:
            f *= 0.72                                   # darker N/S faces sell the 3D look
        return f

    def strip_factor(self, distance: float) -> float:
        return max(0.08, 1.0 - distance / self.max_dist)

    def sprite_factor(self, depth: float, ray: int | None = None) -> float:
        return max(0.18, 1.0 - depth / self.max_dist)


@dataclass(frozen=True)
class Band:
    """One brightness setting: how far you can see before everything is black."""
    level_scale: float
    max_dist: float

    def factor(self, distance: float) -> float:
        return max(0.0, 1.0 - distance / self.max_dist)


DARK, LIT = 0, 1


class Flashlight:
    """A black building. Without light you see `dark_view_tiles`; a flashlight cone, or a lit
    room (`ambient`), shows `light_range_tiles`. The renderer asks which band each screen
    column is in; `on` and `ambient` are set from the game state every frame."""

    def __init__(self, shade_levels: int, gameplay: GameplayConfig, plane_len: float,
                 num_rays: int) -> None:
        self.shade_levels = shade_levels
        self.bands = (Band(shade_levels / gameplay.dark_view_tiles, gameplay.dark_view_tiles),
                      Band(shade_levels / gameplay.light_range_tiles, gameplay.light_range_tiles))
        self.max_dist = self.bands[LIT].max_dist
        self.level_scale = self.bands[LIT].level_scale
        self.on = False
        self.ambient = False
        cone = math.tan(math.radians(gameplay.light_cone_deg) / 2) / plane_len
        self._num_rays = num_rays
        self._dark = bytes([DARK]) * num_rays
        self._lit = bytes([LIT]) * num_rays
        self._cone = bytes(LIT if abs(2.0 * i / num_rays - 1.0) <= cone else DARK
                           for i in range(num_rays))

    def texture_factor(self, level: int, side: int) -> float:
        f = 1.0 - level / (self.shade_levels - 1)
        if side == 1:
            f *= 0.72
        return f

    def strip_factor(self, distance: float) -> float:
        return self.bands[LIT].factor(distance)

    def column_bands(self, num_rays: int) -> bytes:
        """One band index per ray."""
        if num_rays != self._num_rays:
            raise ValueError(f"built for {self._num_rays} rays, asked for {num_rays}")
        return self._lit if self.ambient else self._cone if self.on else self._dark

    def in_beam(self, ray: int, depth: float) -> bool:
        """Is a point on screen column `ray` at this depth inside the flashlight beam?
        Room light does not count."""
        return (self.on and depth <= self.bands[LIT].max_dist
                and 0 <= ray < self._num_rays and self._cone[ray] == LIT)

    def sprite_factor(self, depth: float, ray: int | None = None) -> float:
        cols = self.column_bands(self._num_rays)
        band = cols[ray] if ray is not None and 0 <= ray < self._num_rays else cols[self._num_rays // 2]
        return self.bands[band].factor(depth)
