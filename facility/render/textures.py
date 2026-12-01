"""Procedural textures. A generator is registered under a name; level files refer to it by
that name, so adding a texture never means editing this file's existing code."""
from __future__ import annotations

import random
from typing import Callable

import pygame

from ..config import RenderConfig
from ..world.tiles import Theme
from .lighting import DistanceFog

Generator = Callable[..., pygame.Surface]
GENERATORS: dict[str, Generator] = {}


def register(name: str) -> Callable[[Generator], Generator]:
    """Decorator: @register("rust") def make_rust(size, rng, **args) -> Surface"""
    def wrap(fn: Generator) -> Generator:
        GENERATORS[name] = fn
        return fn
    return wrap


def _clamp(v):
    return max(0, min(255, v))


@register("brick")
def make_brick(size, rng, base, mortar):
    s = pygame.Surface((size, size))
    s.fill(mortar)
    rows, brick_h, brick_w = 8, size // 8, size // 2
    for r in range(rows):
        off = (brick_w // 2) if r % 2 else 0
        for c in range(-1, 3):
            v = rng.randint(-18, 18)
            col = tuple(_clamp(b + v) for b in base)
            pygame.draw.rect(s, col, (c * brick_w + off + 1, r * brick_h + 1, brick_w - 2, brick_h - 2))
    return s


@register("stone")
def make_stone(size, rng, base):
    s = pygame.Surface((size, size))
    for y in range(size):
        for x in range(size):
            v = rng.randint(-14, 14)
            s.set_at((x, y), tuple(_clamp(b + v) for b in base))
    for gx in range(0, size, 32):              # concrete panel seams
        pygame.draw.line(s, (60, 60, 66), (gx, 0), (gx, size - 1))
    pygame.draw.line(s, (60, 60, 66), (0, 0), (size - 1, 0))
    return s


@register("tiles")
def make_tiles(size, rng, a, b):
    s = pygame.Surface((size, size))
    t = size // 4
    for y in range(4):
        for x in range(4):
            pygame.draw.rect(s, a if (x + y) % 2 == 0 else b, (x * t, y * t, t, t))
            pygame.draw.rect(s, (20, 20, 30), (x * t, y * t, t, t), 1)
    return s


@register("planks")
def make_planks(size, rng, base):
    s = pygame.Surface((size, size))
    pw = size // 4
    for i in range(4):
        v = rng.randint(-14, 14)
        col = tuple(_clamp(b + v) for b in base)
        pygame.draw.rect(s, col, (i * pw, 0, pw, size))
        pygame.draw.line(s, (30, 20, 10), (i * pw, 0), (i * pw, size))
        for _ in range(10):
            gx = i * pw + rng.randrange(pw)
            gy = rng.randrange(size - 8)
            pygame.draw.line(s, tuple(max(0, c - 25) for c in col), (gx, gy), (gx, gy + rng.randint(3, 8)))
    return s


@register("hedge")
def make_hedge(size, rng):
    s = pygame.Surface((size, size))
    for y in range(size):
        for x in range(size):
            v = rng.randint(-30, 22)
            s.set_at((x, y), (_clamp(28 + v // 2), _clamp(78 + v), _clamp(34 + v // 2)))
    for _ in range(70):                          # leaf clumps
        x, y = rng.randrange(size), rng.randrange(size)
        c = rng.choice(((20, 56, 24), (46, 112, 48), (34, 90, 38)))
        pygame.draw.circle(s, c, (x, y), rng.randint(2, 4))
    return s


@register("metal")
def make_metal(size, rng):
    s = pygame.Surface((size, size))
    s.fill((92, 100, 112))
    for py_ in range(0, size, 32):
        for px_ in range(0, size, 32):
            pygame.draw.rect(s, (104, 112, 125), (px_ + 1, py_ + 1, 30, 30))
            pygame.draw.rect(s, (58, 63, 72), (px_, py_, 32, 32), 1)
            for cx, cy in ((px_ + 4, py_ + 4), (px_ + 27, py_ + 4), (px_ + 4, py_ + 27), (px_ + 27, py_ + 27)):
                pygame.draw.circle(s, (70, 75, 84), (cx, cy), 1)
    for v in range(40, 54, 3):                   # vent slats
        pygame.draw.line(s, (50, 54, 62), (36, v), (56, v))
    pygame.draw.rect(s, (0, 170, 190), (0, 30, size, 2))   # teal accent stripe
    return s


@register("window")
def make_window(size, rng):
    s = pygame.Surface((size, size))
    s.fill((126, 128, 136))
    pygame.draw.rect(s, (24, 40, 62), (5, 12, 54, 32))
    for k in range(-30, 60, 14):                  # glass reflections
        pygame.draw.line(s, (60, 90, 120), (5 + k, 44), (5 + k + 26, 12))
    pygame.draw.line(s, (255, 214, 120), (8, 40), (30, 40))   # warm light inside
    pygame.draw.rect(s, (70, 72, 80), (5, 12, 54, 32), 2)
    pygame.draw.line(s, (70, 72, 80), (32, 12), (32, 44), 2)
    return s


@register("riser")
def make_riser(size, rng):
    s = pygame.Surface((size, size))
    s.fill((74, 76, 86))
    for y in range(size):
        for x in range(size):
            if y < 14:                            # hazard nosing on the step edge
                s.set_at((x, y), (230, 190, 30) if ((x + y) // 6) % 2 else (30, 30, 34))
            elif y % 8 == 0:
                s.set_at((x, y), (56, 58, 66))
    return s


@register("door")
def make_door(size, rng):
    s = pygame.Surface((size, size))
    s.fill((84, 94, 108))
    for y in range(0, size, 6):                   # shutter ribs
        pygame.draw.line(s, (56, 62, 74), (0, y), (size, y))
        pygame.draw.line(s, (112, 122, 136), (0, y + 1), (size, y + 1))
    for y in range(size - 8, size):               # hazard stripe along the bottom edge
        for x in range(size):
            s.set_at((x, y), (230, 190, 30) if ((x + y) // 6) % 2 else (30, 30, 34))
    pygame.draw.circle(s, (210, 40, 40), (32, 24), 4)           # status light
    pygame.draw.rect(s, (40, 44, 52), (0, 0, size, size), 2)
    return s


def make_orb(color):
    size = 64
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    cx = cy = size // 2
    for r in range(size // 2, 0, -1):
        t = r / (size // 2)
        alpha = int(255 * (1 - t) ** 0.7)
        c = tuple(min(255, int(ch * (1.2 - t * 0.6))) for ch in color)
        pygame.draw.circle(s, (*c, alpha), (cx, cy), r)
    pygame.draw.circle(s, (255, 255, 255, 230), (cx - 8, cy - 8), 5)
    return s.convert_alpha()


class TextureLibrary:
    """Builds a theme's textures and pre-shades each one for every fog level and wall side,
    so the ray loop never tints anything:  shaded[texture_id][side][level] -> Surface."""

    def __init__(self, theme: Theme, render: RenderConfig, lighting: DistanceFog,
                 rng: random.Random) -> None:
        self.size = render.tex_size
        self.ids = theme.texture_ids
        self._theme = theme
        self.shaded: list[list[list[pygame.Surface]]] = []
        for name, spec in theme.textures.items():
            try:
                generator = GENERATORS[spec["generator"]]
            except KeyError:
                raise KeyError(f"texture {name!r}: no generator named {spec.get('generator')!r}; "
                               f"known: {sorted(GENERATORS)}") from None
            base = generator(self.size, rng, **spec.get("args", {}))
            sides = []
            for side in (0, 1):
                levels = []
                for lvl in range(lighting.shade_levels):
                    v = int(255 * lighting.texture_factor(lvl, side))
                    shaded = base.copy()
                    shaded.fill((v, v, v), special_flags=pygame.BLEND_RGB_MULT)
                    levels.append(shaded.convert())
                sides.append(levels)
            self.shaded.append(sides)

    def role(self, role: str) -> int:
        return self._theme.role_id(role)
