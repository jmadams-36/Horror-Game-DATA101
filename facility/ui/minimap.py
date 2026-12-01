from __future__ import annotations

import pygame

from ..ecs import Registry, SpatialGrid
from ..ecs.components import Door, Pickup, Position
from ..events import ChunkChanged, EventBus
from ..render.camera import Camera
from ..world.level import Level
from ..world.tiles import KIND_WALL
from ..world.window import ActiveWindow


class Minimap:
    """Shows the whole level when it is small, otherwise the area around the player.
    The static part is drawn once and reused until the visible area changes."""

    WHOLE_LEVEL_MAX = 64      # tiles per side
    AREA_MAX_PIXELS = 200     # on-screen size of the scrolling view for large levels

    def __init__(self, level: Level, window: ActiveWindow, registry: Registry,
                 spatial: SpatialGrid, bus: EventBus, cell: int = 5,
                 position: tuple[int, int] = (10, 10)) -> None:
        self._level = level
        self._window = window
        self._registry = registry
        self._spatial = spatial
        self._cell = cell
        self._position = position
        self._whole = max(level.width, level.height) <= self.WHOLE_LEVEL_MAX
        if not self._whole:
            self._cell = max(1, min(cell, self.AREA_MAX_PIXELS // window.w))
        self._view = (0, 0, 0, 0)
        self._base: pygame.Surface | None = None
        bus.subscribe(ChunkChanged, lambda _e: self._invalidate())

    def _invalidate(self) -> None:
        if not self._whole:
            self._base = None

    def _build(self) -> None:
        level, cell = self._level, self._cell
        self._view = (0, 0, level.width, level.height) if self._whole else self._window.bounds()
        x0, y0, x1, y1 = self._view
        surf = pygame.Surface(((x1 - x0) * cell, (y1 - y0) * cell), pygame.SRCALPHA)
        surf.fill((0, 0, 0, 130))
        for y in range(y0, y1):
            for x in range(x0, x1):
                tile = level.tile_at(x, y)
                side = cell - (1 if tile.kind == KIND_WALL else 0)
                pygame.draw.rect(surf, tile.map_color, ((x - x0) * cell, (y - y0) * cell, side, side))
        self._base = surf

    def draw(self, screen: pygame.Surface, camera: Camera) -> None:
        if self._base is None:
            self._build()
        cell, registry = self._cell, self._registry
        x0, y0, x1, y1 = self._view
        surf = self._base.copy()
        inside = self._spatial.in_rect(x0, y0, x1, y1)
        for e in inside:
            door = registry.try_get(e, Door)
            if door is not None:
                col = (90, 255, 140, 255) if door.open > 0.5 else (255, 150, 40, 255)
                pygame.draw.rect(surf, col, ((door.tx - x0) * cell, (door.ty - y0) * cell, cell, cell))
        for e in inside:
            if registry.has(e, Pickup):
                pos = registry.get(e, Position)
                pygame.draw.circle(surf, (255, 220, 80),
                                   (int((pos.x - x0) * cell), int((pos.y - y0) * cell)), 2)
        pxp, pyp = (camera.x - x0) * cell, (camera.y - y0) * cell
        pygame.draw.line(surf, (80, 255, 120), (pxp, pyp),
                         (pxp + camera.dir_x * 12, pyp + camera.dir_y * 12), 2)
        pygame.draw.circle(surf, (80, 255, 120), (int(pxp), int(pyp)), 3)
        screen.blit(surf, self._position)
