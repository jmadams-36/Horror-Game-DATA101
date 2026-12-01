from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable

from ..config import GameplayConfig
from ..ecs import Registry
from ..ecs.components import Position
from ..input import InputState


@dataclass
class DialogueBox:
    speaker: str
    portrait: str                                  # art key, e.g. "npc:Mara"
    text: str
    options: list[str] = field(default_factory=list)
    on_choice: Callable[[int], None] = lambda index: None
    anchor: tuple[float, float] | None = None      # walking away from here closes the box


class DialogueSystem:
    """The one text box. Whoever wants to talk opens a DialogueBox; the game keeps running
    underneath. Drawing is ui/textbox.py's job."""

    def __init__(self, registry: Registry, player: int, get_input: Callable[[], InputState],
                 cfg: GameplayConfig) -> None:
        self._registry = registry
        self._player = player
        self._get_input = get_input
        self._cfg = cfg
        self.current: DialogueBox | None = None
        self._typed = 0.0

    @property
    def shown(self) -> str:
        """The part of the text typed out so far."""
        return self.current.text[:int(self._typed)] if self.current else ""

    def open(self, box: DialogueBox) -> None:
        self.current = box
        self._typed = 0.0

    def close(self) -> None:
        self.current = None

    def say(self, text: str) -> None:
        if self.current is not None:
            self.current.text = text
            self._typed = 0.0

    def choose(self, index: int) -> None:
        box = self.current
        if box is not None and 0 <= index < len(box.options):
            box.on_choice(index)

    def update(self, dt: float) -> None:
        box = self.current
        if box is None:
            return
        if box.anchor is not None:
            pos = self._registry.get(self._player, Position)
            if math.hypot(pos.x - box.anchor[0], pos.y - box.anchor[1]) > self._cfg.talk_reach:
                self.close()
                return
        choice = self._get_input().choice
        if choice is not None:
            self.choose(choice)
        if self.current is box:
            self._typed = min(len(box.text), self._typed + self._cfg.typewriter_cps * dt)
