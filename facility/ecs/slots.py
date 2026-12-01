"""Components reserved for the planned game: three NPCs sent on tasks, and a shapeshifter
that may come back in an NPC's place. They are plain data with no systems behind them yet;
the rules are a separate design step (see docs/next-step-npc-monster-questions.md).
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class Npc:
    name: str


@dataclass(slots=True)
class TaskAssignment:
    task_id: str
    target: tuple[int, int] | None = None     # tile where the task is carried out
    status: str = "idle"                      # idle | travelling | working | returning | done


@dataclass(slots=True)
class Dialogue:
    """Lines to show in the text box, keyed by conversation state."""
    lines: dict[str, list[str]] = field(default_factory=dict)

    def lines_for(self, state: str) -> list[str]:
        return self.lines.get(state) or self.lines.get("default", [])


@dataclass(slots=True)
class Disguise:
    """Carried by the shapeshifter while it poses as someone. `tells` name the visual and
    speech differences a renderer or dialogue system should apply."""
    appears_as: int                           # entity id of the NPC being imitated
    tells: list[str] = field(default_factory=list)


@dataclass(slots=True)
class Weapon:
    kind: str
    ammo: int


@dataclass(slots=True)
class Health:
    current: int
    maximum: int

    @property
    def alive(self) -> bool:
        return self.current > 0


@dataclass(slots=True)
class AlwaysActive:
    """Keep simulating this entity even when its chunk is outside the active window
    (an NPC working on a task at the far end of the facility)."""
