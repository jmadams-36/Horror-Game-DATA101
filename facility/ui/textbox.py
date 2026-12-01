from __future__ import annotations

from typing import Any, Callable

import pygame

from ..config import DisplayConfig
from ..systems.dialogue import DialogueBox, DialogueSystem
from .hud import FONT


class TextBox:
    """Draws the DialogueSystem's current box: portrait, name, typed-out text, options."""

    MARGIN = 20
    HEIGHT = 200
    PORTRAIT = 96
    OPTION_H = 21
    OPTIONS_TOP = 86

    def __init__(self, display: DisplayConfig) -> None:
        self._display = display
        self._font = pygame.font.SysFont(FONT, 17)
        self._bold = pygame.font.SysFont(FONT, 18, bold=True)
        self._panel = pygame.Rect(self.MARGIN, display.height - self.HEIGHT - 10,
                                  display.width - 2 * self.MARGIN, self.HEIGHT)
        self._text_x = self._panel.x + self.PORTRAIT + 28

    def option_rects(self, box: DialogueBox | None) -> list[pygame.Rect]:
        if box is None:
            return []
        width = self._panel.right - self._text_x - 14
        return [pygame.Rect(self._text_x, self._panel.y + self.OPTIONS_TOP + i * self.OPTION_H,
                            width, self.OPTION_H)
                for i in range(len(box.options))]

    def option_at(self, pos: tuple[int, int], box: DialogueBox | None) -> int | None:
        for i, rect in enumerate(self.option_rects(box)):
            if rect.collidepoint(pos):
                return i
        return None

    def _wrap(self, text: str, width: int) -> list[str]:
        lines, line = [], ""
        for word in text.split(" "):
            trial = f"{line} {word}".strip()
            if line and self._font.size(trial)[0] > width:
                lines.append(line)
                line = word
            else:
                line = trial
        return lines + [line]

    def draw(self, screen: pygame.Surface, dialogue: DialogueSystem,
             portrait_for: Callable[[str], Any]) -> None:
        box = dialogue.current
        if box is None:
            return
        panel = self._panel
        back = pygame.Surface(panel.size, pygame.SRCALPHA)
        back.fill((8, 10, 14, 225))
        screen.blit(back, panel.topleft)
        pygame.draw.rect(screen, (150, 150, 160), panel, 1)

        frame = pygame.Rect(panel.x + 14, panel.y + 14, self.PORTRAIT, self.PORTRAIT)
        portrait = portrait_for(box.portrait)
        if isinstance(portrait, pygame.Surface):
            screen.blit(pygame.transform.scale(portrait, frame.size), frame.topleft)
        else:
            pygame.draw.rect(screen, (40, 42, 50), frame)
        pygame.draw.rect(screen, (150, 150, 160), frame, 1)

        screen.blit(self._bold.render(box.speaker, True, (255, 230, 140)),
                    (self._text_x, panel.y + 12))
        width = panel.right - self._text_x - 14
        for i, line in enumerate(self._wrap(dialogue.shown, width)[:2]):
            screen.blit(self._font.render(line, True, (235, 235, 235)),
                        (self._text_x, panel.y + 38 + i * 21))

        mouse = pygame.mouse.get_pos()
        for i, (rect, option) in enumerate(zip(self.option_rects(box), box.options)):
            hot = rect.collidepoint(mouse)
            if hot:
                pygame.draw.rect(screen, (50, 54, 66), rect)
            label = self._font.render(f"{i + 1}. {option}", True,
                                      (255, 255, 255) if hot else (170, 200, 255))
            screen.blit(label, (rect.x + 4, rect.y + 1))
