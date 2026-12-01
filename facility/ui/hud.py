from __future__ import annotations

import pygame

from ..config import DisplayConfig
from ..systems.interaction import InteractionSystem
from ..systems.pickups import Progress

FONT = "consolas,menlo,monospace"


class Hud:
    def __init__(self, display: DisplayConfig, progress: Progress,
                 interaction: InteractionSystem, gameplay=None) -> None:
        self._display = display
        self._progress = progress
        self._interaction = interaction
        self._gameplay = gameplay
        self._font = pygame.font.SysFont(FONT, 18)
        self._big = pygame.font.SysFont(FONT, 40, bold=True)

    def draw(self, screen: pygame.Surface, fps: float) -> None:
        if self._gameplay is not None:
            self._draw_game(screen, fps)
            return
        width, height = self._display.width, self._display.height
        progress = self._progress
        hud = self._font.render(f"FPS {fps:4.0f}   Orbs {progress.collected}/{progress.total}",
                                True, (255, 255, 255))
        screen.blit(hud, (width - hud.get_width() - 12, 10))
        pygame.draw.circle(screen, (255, 255, 255), (width // 2, height // 2), 2)

        prompt = self._interaction.prompt()
        if prompt:
            msg = self._font.render(prompt, True, (255, 230, 140))
            screen.blit(msg, msg.get_rect(center=(width // 2, height - 50)))

        if progress.complete:
            msg = self._big.render("ALL ORBS COLLECTED!", True, (255, 230, 120))
            screen.blit(msg, msg.get_rect(center=(width // 2, height // 2 - 80)))

    # ---- the horror game
    def _draw_game(self, screen: pygame.Surface, fps: float) -> None:
        width, height = self._display.width, self._display.height
        game, font = self._gameplay, self._font
        board = game.board
        hud = font.render(f"FPS {fps:4.0f}   Tasks {len(board.done)}/{board.total}",
                          True, (220, 220, 220))
        screen.blit(hud, (width - hud.get_width() - 12, 10))
        pygame.draw.circle(screen, (255, 255, 255), (width // 2, height // 2), 2)

        for i, text in enumerate(game.notices.current()):
            msg = font.render(text, True, (255, 210, 150))
            screen.blit(msg, (14, 12 + i * 22))

        state = game.objectives.state
        attack = game.attack
        if state == "playing" and game.light.ambient:
            self._draw_gun(screen)
        if state == "playing" and attack is not None and attack.active:
            danger = self._big.render(f"{max(0.0, attack.time_left):.1f}", True, (255, 80, 70))
            screen.blit(danger, danger.get_rect(center=(width // 2, 60)))
            rounds = font.render(f"rounds {attack.rounds_left}", True, (255, 220, 200))
            screen.blit(rounds, rounds.get_rect(center=(width // 2, 96)))
        if state == "playing":
            prompt = self._interaction.prompt()
            if prompt:
                msg = font.render(prompt, True, (255, 230, 140))
                screen.blit(msg, msg.get_rect(center=(width // 2, height - 50)))
            return
        shade = pygame.Surface((width, height), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 170))
        screen.blit(shade, (0, 0))
        won = state == "won"
        title = self._big.render("YOU GOT OUT" if won else "YOU DID NOT GET OUT", True,
                                 (190, 255, 190) if won else (255, 90, 80))
        screen.blit(title, title.get_rect(center=(width // 2, height // 2 - 50)))
        if not won:
            why = font.render(game.objectives.reason, True, (230, 230, 230))
            screen.blit(why, why.get_rect(center=(width // 2, height // 2)))
        again = font.render("R to restart", True, (200, 200, 200))
        screen.blit(again, again.get_rect(center=(width // 2, height // 2 + 44)))

    def _draw_gun(self, screen: pygame.Surface) -> None:
        """The office handgun, held low on the right. It does not leave the office."""
        width, height = self._display.width, self._display.height
        x, y = width - 250, height - 150
        pygame.draw.polygon(screen, (52, 54, 60), [(x, y + 40), (x + 150, y + 20), (x + 158, y + 52),
                                                   (x + 60, y + 70), (x + 10, y + 64)])
        pygame.draw.polygon(screen, (38, 40, 46), [(x + 96, y + 58), (x + 150, y + 52),
                                                   (x + 190, y + 150), (x + 130, y + 150)])
        pygame.draw.rect(screen, (24, 24, 28), (x - 6, y + 42, 14, 12))
