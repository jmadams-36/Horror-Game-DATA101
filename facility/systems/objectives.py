"""What must be done, and whether the game is still being played."""
from __future__ import annotations

from ..ecs import Registry
from ..ecs.components import Door, Locked, Position
from ..events import (AllTasksCompleted, EventBus, GameLost, GameWon, Notice, TaskCompleted)
from ..world.placements import Placements

INVENTORY = "inventory"
PLAYING, WON, LOST = "playing", "won", "lost"


def machine_task(machine_id: str) -> str:
    return f"machine:{machine_id}"


class TaskBoard:
    """The list of tasks: which are done, who owns the NPC tasks, who is out on what."""

    def __init__(self, bus: EventBus, npc_tasks: dict[int, list[str]],
                 machine_ids: list[str]) -> None:
        self._bus = bus
        self._remaining = {npc: list(tasks) for npc, tasks in npc_tasks.items()}
        self.npc_task_names = tuple(t for tasks in npc_tasks.values() for t in tasks)
        self.other_ids = tuple(machine_task(m) for m in machine_ids) + (INVENTORY,)
        self.all_ids = self.npc_task_names + self.other_ids
        self.done: set[str] = set()
        self.away: dict[int, str] = {}           # npc -> the task they are out on
        self._announced = False

    @property
    def total(self) -> int:
        return len(self.all_ids)

    @property
    def left(self) -> int:
        return self.total - len(self.done)

    @property
    def npc_tasks_done(self) -> int:
        return sum(1 for t in self.npc_task_names if t in self.done)

    @property
    def npc_tasks_left(self) -> int:
        return len(self.npc_task_names) - self.npc_tasks_done

    def remaining(self, npc: int) -> list[str]:
        return self._remaining.get(npc, [])

    def complete(self, task_id: str) -> None:
        if task_id in self.done or task_id not in self.all_ids:
            return
        self.done.add(task_id)
        for tasks in self._remaining.values():
            if task_id in tasks:
                tasks.remove(task_id)
        self._bus.publish(TaskCompleted(task_id))
        if self.left == 0 and not self._announced:
            self._announced = True
            self._bus.publish(AllTasksCompleted())

    def reassign(self, dead: int, living: list[int]) -> None:
        """Hand a dead NPC's tasks out one at a time, each to whoever has the fewest left."""
        tasks = self._remaining.get(dead, [])
        self.away.pop(dead, None)
        if not living:
            return
        for task in list(tasks):
            heir = min(living, key=lambda npc: (len(self._remaining[npc]), npc))
            self._remaining[heir].append(task)
        tasks.clear()


class Notices:
    """Short on-screen messages; they stand in for sound."""

    def __init__(self, bus: EventBus, seconds: float) -> None:
        self._seconds = seconds
        self._items: list[list] = []             # [text, age]
        bus.subscribe(Notice, lambda e: self._items.append([e.text, 0.0]))

    def current(self) -> list[str]:
        return [text for text, _ in self._items]

    def update(self, dt: float) -> None:
        for item in self._items:
            item[1] += dt
        self._items = [i for i in self._items if i[1] < self._seconds][-4:]


class Objectives:
    """Keeps the exit locked until every task is done, and decides when the game is over."""

    EXIT_LOCKED = "Exit locked"

    def __init__(self, bus: EventBus, registry: Registry, player: int, placements: Placements,
                 board: TaskBoard) -> None:
        self._bus = bus
        self._registry = registry
        self._player = player
        self._placements = placements
        self.board = board
        self.state = PLAYING
        self.reason = ""
        self._exit_door = next((e for e, d in registry.query(Door)
                                if (d.tx, d.ty) == placements.exit_door), None)
        if self._exit_door is not None:
            registry.add(self._exit_door, Locked(self.EXIT_LOCKED))
        bus.subscribe(AllTasksCompleted, self._unlock)
        bus.subscribe(GameLost, self._lost)
        bus.subscribe(GameWon, self._won)

    def _unlock(self, _event: AllTasksCompleted) -> None:
        if self._exit_door is not None:
            self._registry.remove(self._exit_door, Locked)
        self._bus.publish(Notice("The exit is unlocked."))

    def _lost(self, event: GameLost) -> None:
        if self.state == PLAYING:
            self.state, self.reason = LOST, event.reason

    def _won(self, _event: GameWon) -> None:
        if self.state == PLAYING:
            self.state = WON

    def update(self, dt: float) -> None:
        pos = self._registry.get(self._player, Position)
        if self.state == PLAYING and self._placements.in_exit(pos.x, pos.y):
            self._bus.publish(GameWon())
