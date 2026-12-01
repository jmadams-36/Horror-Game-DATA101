from __future__ import annotations

import pygame

from ..config import DisplayConfig, GameplayConfig
from ..systems.machines import Attempt
from .hud import FONT


class MachineBar:
    """The timing bar shown while fixing a machine."""

    def __init__(self, display: DisplayConfig, cfg: GameplayConfig) -> None:
        self._cfg = cfg
        self._font = pygame.font.SysFont(FONT, 16)
        self._rect = pygame.Rect(display.width // 2 - 200, display.height - 120, 400, 26)

    def draw(self, screen: pygame.Surface, attempt: Attempt | None) -> None:
        if attempt is None:
            return
        r = self._rect
        pygame.draw.rect(screen, (20, 22, 26), r)
        zone = pygame.Rect(r.x + int(attempt.zone_start * r.w), r.y,
                           int(self._cfg.machine_zone * r.w), r.h)
        pygame.draw.rect(screen, (60, 170, 90), zone)
        pygame.draw.rect(screen, (190, 190, 200), r, 2)
        x = r.x + int(attempt.marker * r.w)
        pygame.draw.rect(screen, (255, 240, 120), (x - 2, r.y - 5, 4, r.h + 10))
        label = self._font.render(f"{attempt.hits}/{self._cfg.machine_hits}", True, (230, 230, 230))
        screen.blit(label, (r.right + 10, r.y + 4))
