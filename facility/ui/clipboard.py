from __future__ import annotations

import pygame

from ..config import DisplayConfig
from ..systems.npc_tasks import DEAD, IDLE, NpcTaskSystem
from ..systems.objectives import INVENTORY, TaskBoard
from .hud import FONT


class Clipboard:
    """Hold Q: who is out on what, and what is left to do."""

    def __init__(self, display: DisplayConfig) -> None:
        self._display = display
        self._font = pygame.font.SysFont(FONT, 16)
        self._bold = pygame.font.SysFont(FONT, 17, bold=True)

    def lines(self, board: TaskBoard, npcs: NpcTaskSystem) -> list[tuple[str, bool]]:
        """(text, is_heading) rows."""
        rows: list[tuple[str, bool]] = [(f"CLIPBOARD   {len(board.done)}/{board.total} done", True)]
        for npc in npcs.ids:
            status = npcs.status(npc)
            if status == DEAD:
                where = "gone"
            elif status == IDLE:
                where = "in the office"
            else:
                where = f"out: {board.away.get(npc, '?')}"
            rows.append((f"{npcs.name(npc)} - {where}", True))
            rows += [(f"   [ ] {task}", False) for task in board.remaining(npc)]
        rows.append(("You", True))
        for task_id in board.other_ids:
            if task_id not in board.done:
                label = "Inventory check" if task_id == INVENTORY else \
                    f"Fix machine {task_id.split(':')[1]}"
                rows.append((f"   [ ] {label}", False))
        return rows

    def draw(self, screen: pygame.Surface, board: TaskBoard, npcs: NpcTaskSystem) -> None:
        rows = self.lines(board, npcs)
        line_h = 19
        w, h = 380, len(rows) * line_h + 24
        x, y = 16, max(8, (self._display.height - h) // 2)
        back = pygame.Surface((w, h), pygame.SRCALPHA)
        back.fill((226, 220, 200, 235))
        screen.blit(back, (x, y))
        pygame.draw.rect(screen, (90, 70, 50), (x, y, w, h), 2)
        for i, (text, heading) in enumerate(rows):
            font = self._bold if heading else self._font
            screen.blit(font.render(text, True, (30, 28, 26)), (x + 12, y + 12 + i * line_h))
