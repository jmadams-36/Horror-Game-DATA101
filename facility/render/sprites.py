"""Billboard sprites, clipped column by column against the walls' depth buffer."""
from __future__ import annotations

import math

import pygame

from ..config import DisplayConfig
from ..ecs import Registry, SpatialGrid
from ..ecs.components import BeamOnly, Hover, Position, Sprite
from ..world.window import ActiveWindow
from .camera import Camera
from .lighting import DistanceFog


class SpriteRenderer:
    NEAR = 0.15
    MAX_SIZE = 1600
    CACHE_MAX_SIZE = 256        # larger scaled sprites are rare and big: do not keep them
    CACHE_ENTRIES = 512

    def __init__(self, display: DisplayConfig, lighting: DistanceFog, registry: Registry,
                 spatial: SpatialGrid, window: ActiveWindow) -> None:
        self._display = display
        self._lighting = lighting
        self._registry = registry
        self._spatial = spatial
        self._window = window
        self._cache: dict[tuple[int, int, int], pygame.Surface] = {}

    def _scaled(self, surface: pygame.Surface, size: int, fog: int) -> pygame.Surface:
        """The sprite at `size` pixels, darkened to fog level `fog` (0..255). Scaling and
        tinting dominate the cost of a sprite, and the same results recur frame after frame."""
        key = (id(surface), size, fog)
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        scaled = pygame.transform.scale(surface, (size, size))
        scaled.fill((fog, fog, fog, 255), special_flags=pygame.BLEND_RGBA_MULT)
        if size <= self.CACHE_MAX_SIZE:
            if len(self._cache) >= self.CACHE_ENTRIES:
                self._cache.clear()
            self._cache[key] = scaled
        return scaled

    def render(self, screen: pygame.Surface, camera: Camera, zbuf: list[float], t: float) -> None:
        display, registry = self._display, self._registry
        WIDTH, HEIGHT, HALF, SCALE, NUM_RAYS = (display.width, display.height, display.half,
                                                display.scale, display.num_rays)
        dirx, diry, plx, ply = camera.dir_x, camera.dir_y, camera.plane_x, camera.plane_y
        inv_det = 1.0 / (plx * diry - dirx * ply)

        # Anything outside the active window is behind its solid edge, so only look inside.
        visible = []
        for e in self._spatial.in_rect(*self._window.bounds()):
            sprite = registry.try_get(e, Sprite)
            if sprite is None:
                continue
            pos = registry.get(e, Position)
            dx, dy = pos.x - camera.x, pos.y - camera.y
            tx = inv_det * (diry * dx - dirx * dy)       # sideways in camera space
            ty = inv_det * (-ply * dx + plx * dy)        # depth
            if ty > self.NEAR:
                visible.append((ty, tx, e, sprite, pos))
        visible.sort(key=lambda v: -v[0])                # painter's order: far to near

        for ty, tx, e, sprite, pos in visible:
            screen_x = int(WIDTH / 2 * (1 + tx / ty))
            unit = HEIGHT / ty                           # pixels per wall unit at this depth
            size = int(unit * sprite.scale)
            if size < 2 or size > self.MAX_SIZE:
                continue
            centre_ray = screen_x // SCALE
            if registry.has(e, BeamOnly) and not self._lighting.in_beam(centre_ray, ty):
                continue
            hover = registry.try_get(e, Hover)
            z = pos.z + sprite.z_offset
            if hover is not None:
                z = z + math.sin(t * hover.speed + hover.phase) * hover.amplitude
            x0 = screen_x - size // 2
            y0 = int(HALF - (z - camera.eye) * unit - size / 2)

            start = max(0, x0)
            end = min(WIDTH, x0 + size)
            scaled = None
            for x in range(start - start % SCALE, end, SCALE):
                ray = x // SCALE
                if 0 <= ray < NUM_RAYS and ty < zbuf[ray]:
                    sx = max(0, x - x0)
                    w = min(SCALE, size - sx)
                    if w > 0:
                        if scaled is None:               # only pay for sprites that show
                            fog = int(255 * self._lighting.sprite_factor(ty, centre_ray))
                            if fog <= 0:
                                break                    # too dark to see at all
                            scaled = self._scaled(sprite.surface, size, fog)
                        screen.blit(scaled, (x0 + sx, y0), (sx, 0, w, size))
