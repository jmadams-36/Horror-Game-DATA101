from __future__ import annotations

import dataclasses
import random
from dataclasses import dataclass
from typing import Callable

from ..config import GameplayConfig
from ..ecs import Registry
from ..ecs.components import Door, Interactable, Position
from ..events import (EventBus, GameLost, ImposterArrived, ImposterDismissed, Notice,
                      NpcDied)
from ..world.placements import Placements
from . import imposter
from .dialogue import DialogueBox, DialogueSystem
from .doors import DOOR_KIND
from .npc_tasks import NpcTaskSystem
from .objectives import TaskBoard

OFFICE_DOOR_KIND = "office_door"
FRIGHTENED_LINE = "Let me in, there's something out here."
GREETINGS = ("It's {name}. Job's done, open up.", "{name} here. All finished.")
KNOCK_NOTICE = "Someone is knocking at the office door."
QUESTIONS = ("who", "task", "again")
OPTIONS = ["Who is it?", "What were you doing?", "Say that again.", "Let them in", "Send them away"]
SPEAKER = "At the door"


@dataclass
class Visitor:
    """Someone on the other side of the office door."""
    npc: int
    name: str
    task_id: str
    imposter: bool = False
    frightened: bool = False           # opened with FRIGHTENED_LINE
    tells: frozenset = frozenset()     # imposter only: "name" | "task" | "repeat"
    fake_name: str = ""
    fake_task: str = ""
    due: float = 0.0                   # earliest time they may step up to the door
    rolled: bool = False               # already had their chance of being replaced


class DoorEncounterSystem:
    """Returning NPCs queue up outside the office. One at a time steps up and knocks, but
    only while the player is inside with the door shut. The player talks through the door
    and lets them in or sends them away. Also the interaction handler for the office door
    while someone is at it."""

    def __init__(self, registry: Registry, bus: EventBus, board: TaskBoard,
                 placements: Placements, dialogue: DialogueSystem, npcs: NpcTaskSystem,
                 player: int, cfg: GameplayConfig, rng: random.Random) -> None:
        self._registry = registry
        self._bus = bus
        self._board = board
        self._placements = placements
        self._dialogue = dialogue
        self._npcs = npcs
        self._player = player
        self._cfg = cfg
        self.rng = rng
        self.waiting: list[Visitor] = []
        self.at_door: Visitor | None = None
        self._clock = 0.0
        self._last_line = ""
        self._clean_line = ""
        self._since_knock = 0.0
        self._door = next((e for e, d in registry.query(Door)
                           if (d.tx, d.ty) == placements.office_door), None)
        #: False from the moment the monster poses at the door until it is dealt with
        self.monster_free = True
        #: what happens when the imposter is let in (the attack system takes this over)
        self.on_imposter_let_in: Callable[[Visitor], None] = \
            lambda visitor: bus.publish(GameLost("You let it in."))
        bus.subscribe(ImposterDismissed, self._imposter_gone)

    @property
    def posing(self) -> bool:
        """The imposter is at the door right now."""
        return self.at_door is not None and self.at_door.imposter

    # ---- arrivals
    def arrive(self, npc: int, task_id: str) -> None:
        self.waiting.append(Visitor(npc, self._npcs.name(npc), task_id, due=self._clock))

    def _can_knock(self) -> bool:
        if not self.monster_free:
            return False                           # it is inside: the attack is running
        pos = self._registry.get(self._player, Position)
        if not self._placements.in_office(pos.x, pos.y):
            return False
        if self._door is None:
            return True
        door = self._registry.get(self._door, Door)
        return door.open == 0.0 and door.target == 0

    def _next_due(self) -> Visitor | None:
        due = [v for v in self.waiting if v.due <= self._clock]
        return min(due, key=lambda v: v.due) if due else None

    def _step_up(self, visitor: Visitor) -> None:
        if not visitor.rolled:
            visitor.rolled = True
            chance = imposter.replacement_chance(self._board.npc_tasks_done, self._cfg)
            if self.rng.random() < chance:
                # The thing comes in their place. The real one is still out there and
                # stays in the queue, to return once this is dealt with.
                self.monster_free = False
                self._bus.publish(ImposterArrived(visitor.npc))
                self._present(imposter.make_imposter(visitor, self._board.npc_task_names,
                                                     self.rng))
                return
        self.waiting.remove(visitor)
        visitor.frightened = self.rng.random() < self._cfg.frightened_line_chance
        self._present(visitor)

    def _present(self, visitor: Visitor) -> None:
        self.at_door = visitor
        if visitor.frightened:
            self._last_line = FRIGHTENED_LINE
        else:
            self._last_line = self.rng.choice(GREETINGS).format(name=visitor.name)
        if self._door is not None:
            self._registry.get(self._door, Interactable).kind = OFFICE_DOOR_KIND
        self._clean_line = self._last_line
        self._since_knock = 0.0
        self._bus.publish(Notice(KNOCK_NOTICE))

    # ---- the conversation
    def ask(self, question: str) -> str:
        """`question` is "who", "task" or "again". Returns what the visitor says."""
        if self.at_door is None:
            return ""
        said = self._answer(self.at_door, question)
        if question != "again":                    # "again" repeats what was meant, not the slip
            self._clean_line = imposter.answer(
                dataclasses.replace(self.at_door, imposter=False), question, "", self.rng)
        self._last_line = said
        return said

    def _answer(self, visitor: Visitor, question: str) -> str:
        return imposter.answer(visitor, question, self._clean_line, self.rng)

    def let_in(self) -> None:
        visitor = self.at_door
        if visitor is None:
            return
        self._resolve()
        if visitor.imposter:
            self.on_imposter_let_in(visitor)       # monster_free stays False until dismissed
            return
        self._board.complete(visitor.task_id)
        self._npcs.come_home(visitor.npc)

    def send_away(self) -> None:
        visitor = self.at_door
        if visitor is None:
            return
        self._resolve()
        if visitor.imposter:
            self._bus.publish(ImposterDismissed("sent_away"))
        elif visitor.frightened:
            self._die(visitor)
        else:
            self._npcs.send_back_out(visitor.npc)

    def _die(self, visitor: Visitor) -> None:
        """They were telling the truth, and you left them out there."""
        self._npcs.kill(visitor.npc)
        living = self._npcs.living()
        self._board.reassign(visitor.npc, living)
        self._bus.publish(NpcDied(visitor.npc))
        self._bus.publish(Notice(f"A scream in the hallway. {visitor.name} is gone."))
        if not living and self._board.npc_tasks_left:
            self._bus.publish(GameLost("No one is left to finish the work."))

    def _resolve(self) -> None:
        """The visitor is dealt with; whoever is already waiting comes `knock_gap` later."""
        self.at_door = None
        if self._door is not None:
            self._registry.get(self._door, Interactable).kind = DOOR_KIND
        self._dialogue.close()
        earliest = self._clock + self._cfg.knock_gap
        for visitor in self.waiting:
            visitor.due = max(visitor.due, earliest)

    def _imposter_gone(self, _event: ImposterDismissed) -> None:
        """Everyone held back behind the imposter now arrives one by one, spaced out."""
        self.monster_free = True
        due = self._clock
        for visitor in sorted(self.waiting, key=lambda v: v.due):
            due += self._cfg.held_back_spacing
            visitor.due = due

    # ---- interaction handler (the office door, while someone is at it)
    def _player_inside(self) -> bool:
        pos = self._registry.get(self._player, Position)
        return self._placements.in_office(pos.x, pos.y)

    def prompt(self, actor: int, target: int) -> str:
        return "[E] answer the door" if self._player_inside() else ""

    def interact(self, actor: int, target: int, in_reach: list[int]) -> None:
        if self.at_door is None or not self._player_inside():
            return
        tx, ty = self._placements.office_door
        self._dialogue.open(DialogueBox(SPEAKER, "door", self._last_line, list(OPTIONS),
                                        self._chosen, anchor=(tx + 0.5, ty + 0.5)))

    def _chosen(self, index: int) -> None:
        if index < len(QUESTIONS):
            self._dialogue.say(self.ask(QUESTIONS[index]))
        elif index == 3:
            self.let_in()
        else:
            self.send_away()

    # ---- system
    def update(self, dt: float) -> None:
        self._clock += dt
        if self.at_door is not None:
            self._since_knock += dt
            if self._since_knock >= self._cfg.knock_repeat:
                self._since_knock = 0.0
                self._bus.publish(Notice(KNOCK_NOTICE))
            return
        visitor = self._next_due()
        if visitor is not None and self._can_knock():
            self._step_up(visitor)
