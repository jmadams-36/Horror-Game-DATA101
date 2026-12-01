"""How the thing at the door differs from the colleague it copies. Pure functions: the door
system decides when to use them."""
from __future__ import annotations

import dataclasses
import random
from typing import Sequence

from ..config import GameplayConfig

TELLS = ("name", "task", "repeat")


def replacement_chance(npc_tasks_done: int, cfg: GameplayConfig) -> float:
    """The chance that a returning NPC is the imposter; it rises as the work gets done."""
    return min(cfg.replace_cap, cfg.replace_base + cfg.replace_per_task * npc_tasks_done)


def pick_tells(rng: random.Random) -> frozenset:
    """One or two tells per encounter, never all three."""
    return frozenset(rng.sample(TELLS, rng.choice((1, 2))))


def misspell(name: str, rng: random.Random) -> str:
    """The name, slightly wrong: one inner letter doubled, or two neighbours swapped."""
    inner = range(1, len(name))
    options = [name[:i] + name[i] + name[i:] for i in inner]
    options += [name[:i] + name[i + 1] + name[i] + name[i + 2:]
                for i in range(1, len(name) - 1) if name[i] != name[i + 1]]
    options = [o for o in options if o != name] or [name + name[-1]]
    return rng.choice(options)


def wrong_task(task: str, all_tasks: Sequence[str], rng: random.Random) -> str:
    return rng.choice([t for t in all_tasks if t != task])


def stutter(line: str, rng: random.Random) -> str:
    """The line with one word said twice."""
    words = line.split()
    if not words:
        return line
    i = rng.randrange(len(words))
    echo = words[i].rstrip(".,:!?")
    return " ".join(words[:i] + [echo or words[i]] + words[i:])


def make_imposter(real, all_tasks: Sequence[str], rng: random.Random):
    """A copy of a real visitor with the imposter's tells. It always opens frightened."""
    return dataclasses.replace(
        real, imposter=True, frightened=True, tells=pick_tells(rng),
        fake_name=misspell(real.name, rng), fake_task=wrong_task(real.task_id, all_tasks, rng))


def answer(visitor, question: str, last_line: str, rng: random.Random) -> str:
    """What the visitor says to "who", "task" or "again". Each tell shows on one question
    only, so asking a single question can miss it; the stutter shows on any answer."""
    tells = visitor.tells if visitor.imposter else frozenset()
    if question == "who":
        line = f"It's {visitor.fake_name if 'name' in tells else visitor.name}."
    elif question == "task":
        line = f"I was on: {visitor.fake_task if 'task' in tells else visitor.task_id}."
    else:
        line = last_line
    return stutter(line, rng) if "repeat" in tells else line
