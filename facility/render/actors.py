"""Code-drawn stand-ins for people, the creature and the things you can use. Each is a
square surface with per-pixel alpha; swap any of them for a loaded image later by returning
it from sprite_for / portrait_for under the same key:

    "npc:<name>"   "creature"   "spot"   "machine"   "checklist"
"""
from __future__ import annotations

import random

import pygame

SIZE = 96
NPC_COLORS = {"Mara": (196, 112, 52), "Tobin": (62, 118, 176), "Elise": (84, 150, 100)}
SKIN = (214, 178, 150)


def _blank(size: int = SIZE) -> pygame.Surface:
    return pygame.Surface((size, size), pygame.SRCALPHA)


def _coverall_color(name: str) -> tuple[int, int, int]:
    if name in NPC_COLORS:
        return NPC_COLORS[name]
    rng = random.Random(name)
    return tuple(rng.randint(70, 190) for _ in range(3))


def make_npc(name: str) -> pygame.Surface:
    """A standing figure in a coloured coverall, feet on the bottom edge."""
    s, c = _blank(), _coverall_color(name)
    dark = tuple(int(v * 0.6) for v in c)
    pygame.draw.rect(s, dark, (36, 62, 10, 34))                       # legs
    pygame.draw.rect(s, dark, (50, 62, 10, 34))
    pygame.draw.rect(s, c, (32, 30, 32, 36), border_radius=5)         # torso
    pygame.draw.rect(s, c, (25, 32, 8, 30), border_radius=3)          # arms
    pygame.draw.rect(s, c, (63, 32, 8, 30), border_radius=3)
    pygame.draw.rect(s, (230, 220, 90), (32, 44, 32, 4))              # hi-vis band
    pygame.draw.circle(s, SKIN, (48, 20), 10)                         # head
    pygame.draw.rect(s, (40, 40, 44), (39, 8, 18, 7), border_radius=3)   # cap
    pygame.draw.rect(s, (30, 30, 34), (44, 19, 3, 2))                 # eyes
    pygame.draw.rect(s, (30, 30, 34), (50, 19, 3, 2))
    return s


def make_portrait(name: str) -> pygame.Surface:
    s, c = _blank(), _coverall_color(name)
    s.fill((26, 28, 34))
    pygame.draw.rect(s, c, (16, 66, 64, 30), border_radius=8)
    pygame.draw.circle(s, SKIN, (48, 42), 24)
    pygame.draw.rect(s, (40, 40, 44), (26, 14, 44, 16), border_radius=6)
    pygame.draw.rect(s, (30, 30, 34), (37, 40, 6, 4))
    pygame.draw.rect(s, (30, 30, 34), (53, 40, 6, 4))
    pygame.draw.line(s, (120, 80, 70), (40, 56), (56, 56), 2)
    return s


def make_creature(rng: random.Random) -> pygame.Surface:
    """Something long-limbed hanging in the dark, with a line dropping from it like a lure."""
    s = _blank()
    body = (16, 14, 20)
    pygame.draw.ellipse(s, body, (26, 4, 44, 34))
    for i in range(7):                                                # limbs reaching down
        x = 28 + i * 7
        end = (x + rng.randint(-10, 10), rng.randint(52, 78))
        pygame.draw.line(s, body, (x, 30), end, 3)
        pygame.draw.line(s, body, end, (end[0] + rng.randint(-6, 6), end[1] + 12), 2)
    pygame.draw.line(s, (60, 54, 70), (48, 36), (48, 95), 1)          # the line to the body
    for ex in (38, 48, 58):                                           # pale eyes
        pygame.draw.circle(s, (220, 226, 200), (ex, 18), 3)
        pygame.draw.circle(s, (10, 10, 10), (ex, 18), 1)
    return s


def make_spot() -> pygame.Surface:
    s = _blank(32)
    for r, a in ((15, 60), (11, 120), (7, 255)):
        pygame.draw.circle(s, (255, 70, 50, a), (16, 16), r)
    pygame.draw.circle(s, (255, 240, 200), (16, 16), 3)
    return s


def make_machine(rng: random.Random) -> pygame.Surface:
    s = _blank()
    pygame.draw.rect(s, (70, 76, 84), (14, 26, 68, 70), border_radius=4)
    pygame.draw.rect(s, (40, 44, 50), (20, 32, 56, 26))
    for i in range(4):
        col = (220, 60, 50) if rng.random() < 0.5 else (240, 190, 60)
        pygame.draw.circle(s, col, (28 + i * 14, 45), 4)
    pygame.draw.rect(s, (30, 32, 36), (22, 66, 52, 22))
    for i in range(5):
        pygame.draw.line(s, (70, 76, 84), (26 + i * 10, 68), (26 + i * 10, 86), 2)
    return s


def make_checklist() -> pygame.Surface:
    s = _blank()
    pygame.draw.rect(s, (120, 86, 52), (26, 30, 44, 60), border_radius=3)
    pygame.draw.rect(s, (232, 228, 214), (30, 38, 36, 48))
    pygame.draw.rect(s, (150, 150, 156), (40, 26, 16, 10), border_radius=2)
    for i in range(5):
        pygame.draw.line(s, (90, 90, 100), (34, 46 + i * 8), (62, 46 + i * 8), 2)
    return s


class ActorArt:
    def __init__(self, rng: random.Random) -> None:
        self._rng = rng
        self._sprites: dict[str, pygame.Surface] = {}
        self._portraits: dict[str, pygame.Surface] = {}

    def sprite_for(self, key: str) -> pygame.Surface:
        if key not in self._sprites:
            self._sprites[key] = self._make(key).convert_alpha()
        return self._sprites[key]

    def portrait_for(self, key: str) -> pygame.Surface:
        if key not in self._portraits:
            if key.startswith("npc:"):
                made = make_portrait(key[4:])
            else:
                made = _blank()
                made.fill((14, 14, 18))
            self._portraits[key] = made.convert_alpha()
        return self._portraits[key]

    def _make(self, key: str) -> pygame.Surface:
        if key.startswith("npc:"):
            return make_npc(key[4:])
        if key == "creature":
            return make_creature(self._rng)
        if key == "spot":
            return make_spot()
        if key == "machine":
            return make_machine(self._rng)
        if key == "checklist":
            return make_checklist()
        raise KeyError(f"no art for {key!r}")
