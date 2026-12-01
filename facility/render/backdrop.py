"""Sky, far ground and the pre-shaded floor / roof strips."""
from __future__ import annotations

import math
import random

import pygame

from ..config import DisplayConfig, RenderConfig, WorldConfig
from ..world.tiles import Theme
from .lighting import DistanceFog


class Backdrop:
    def __init__(self, display: DisplayConfig, world: WorldConfig, render: RenderConfig,
                 lighting: DistanceFog, theme: Theme) -> None:
        self._d = display
        self._world = world
        self._lighting = lighting
        self._sky_w = int(display.width * math.tau / display.fov)    # a full 360 degree strip
        self._sky = self._make_sky()
        self._ground = self._make_ground()
        colors = theme.floor_colors
        #: indexed by floor id; None means the backdrop already shows that floor
        self.floor_strips = [None] + [self._make_floor_strip(colors[i])
                                      for i in range(1, len(colors) + 1)]
        self.roof_strip = self._make_roof_strip(theme.roof_color)
        #: with banded lighting: (floor_strips, roof_strip) per band, else None
        self.band_strips = None
        if lighting.bands:
            self.band_strips = [
                ([None] + [self._make_floor_strip(colors[i], band.factor)
                           for i in range(1, len(colors) + 1)],
                 self._make_roof_strip(theme.roof_color, band.factor))
                for band in lighting.bands]

    def draw(self, screen: pygame.Surface, angle: float) -> None:
        if self.band_strips is not None:              # a dark building has no sky
            screen.fill((0, 0, 0))
            return
        sky_w, width = self._sky_w, self._d.width
        off = int(angle / math.tau * sky_w) % sky_w
        screen.blit(self._sky, (-off, 0))
        if off + width > sky_w:
            screen.blit(self._sky, (sky_w - off, 0))
        screen.blit(self._ground, (0, self._d.half))

    def _make_sky(self) -> pygame.Surface:
        sky_w, half = self._sky_w, self._d.half
        sky = pygame.Surface((sky_w, half))
        for y in range(half):
            t = y / half
            glow = t ** 4
            col = (int(6 + 58 * t ** 1.4 + 70 * glow), int(8 + 60 * t ** 1.4 + 38 * glow),
                   int(28 + 78 * t ** 1.4 + 30 * glow))
            sky.fill(col, (0, y, sky_w, 1))
        rng = random.Random(11)
        for _ in range(900):                  # stars, thinning out toward the horizon
            x = rng.randrange(sky_w)
            y = int((rng.random() ** 1.6) * half * 0.9)
            b = rng.randint(120, 255)
            sky.set_at((x, y), (b, b, min(255, b + 10)))
        mx, my = int(sky_w * 0.30), int(half * 0.28)
        for r, col in ((46, (26, 32, 62)), (34, (40, 48, 82)), (24, (70, 80, 110))):
            pygame.draw.circle(sky, col, (mx, my), r)
        pygame.draw.circle(sky, (232, 232, 214), (mx, my), 17)
        pygame.draw.circle(sky, (206, 206, 190), (mx - 5, my - 3), 4)
        pygame.draw.circle(sky, (206, 206, 190), (mx + 6, my + 5), 3)
        return sky.convert()

    def _make_ground(self) -> pygame.Surface:
        width, half = self._d.width, self._d.half
        g = pygame.Surface((width, half))
        for y in range(half):
            t = y / half
            g.fill((int(12 + 18 * t), int(26 + 34 * t), int(16 + 12 * t)), (0, y, width, 1))
        return g.convert()

    def _make_floor_strip(self, color, factor=None) -> pygame.Surface:
        """A scale-pixel-wide strip whose brightness fades with screen row (= distance)."""
        d, factor = self._d, factor or self._lighting.strip_factor
        s = pygame.Surface((d.scale, d.height))
        for y in range(d.half, d.height):
            t = (self._world.eye_h * d.height) / (y - d.half + 0.5)
            f = factor(t)
            s.fill(tuple(int(c * f) for c in color), (0, y, d.scale, 1))
        return s.convert()

    def _make_roof_strip(self, color, factor=None) -> pygame.Surface:
        d, factor = self._d, factor or self._lighting.strip_factor
        s = pygame.Surface((d.scale, d.height))
        for y in range(d.half):
            t = ((self._world.ceil_h - self._world.eye_h) * d.height) / (d.half - y + 0.5)
            f = factor(t)
            s.fill(tuple(int(c * f) for c in color), (0, y, d.scale, 1))
        return s.convert()
