"""A small publish/subscribe bus so systems can react to each other without importing each other."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Any, Callable


class EventBus:
    def __init__(self) -> None:
        self._handlers: dict[type, list[Callable[[Any], None]]] = defaultdict(list)

    def subscribe(self, event_type: type, handler: Callable[[Any], None]) -> None:
        self._handlers[event_type].append(handler)

    def publish(self, event: Any) -> None:
        for handler in tuple(self._handlers.get(type(event), ())):
            handler(event)


@dataclass(frozen=True)
class DoorToggled:
    entity: int
    target: int            # 0 closing, 1 opening


@dataclass(frozen=True)
class PickupSpawned:
    entity: int


@dataclass(frozen=True)
class PickupCollected:
    entity: int


@dataclass(frozen=True)
class AllPickupsCollected:
    pass


@dataclass(frozen=True)
class ChunkChanged:
    cx: int
    cy: int


# ---- game rules

@dataclass(frozen=True)
class Notice:
    """Text to show the player for a few seconds (stands in for sound)."""
    text: str


@dataclass(frozen=True)
class TaskCompleted:
    task_id: str


@dataclass(frozen=True)
class AllTasksCompleted:
    pass


@dataclass(frozen=True)
class NpcSent:
    npc: int
    task_id: str


@dataclass(frozen=True)
class NpcDied:
    npc: int


@dataclass(frozen=True)
class NoiseMade:
    x: float
    y: float


@dataclass(frozen=True)
class ImposterArrived:
    """The monster has left the halls to pose at the office door."""
    npc: int = 0           # the NPC it is posing as


@dataclass(frozen=True)
class ImposterDismissed:
    how: str               # "sent_away" | "repelled"


@dataclass(frozen=True)
class GameWon:
    pass


@dataclass(frozen=True)
class GameLost:
    reason: str
