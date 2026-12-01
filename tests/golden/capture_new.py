"""Run the restructured game headless under the same scripted input and hash every frame."""
from __future__ import annotations

import hashlib
import time
from pathlib import Path

import pygame

from facility.config import GameConfig
from facility.game import Game
from facility.input import state_from_pygame
from golden.scripted import FakeClock

ROOT = Path(__file__).resolve().parents[2]


_tobytes = getattr(pygame.image, "tobytes", None) or pygame.image.tostring


class _Keys:
    def __init__(self, held):
        self._held = held

    def __getitem__(self, key):
        return key in self._held


class ScriptedInput:
    def __init__(self, script):
        self._script = script
        self.i = 0

    def poll(self):
        f = self._script[self.i]
        self.i += 1
        events = [pygame.event.Event(pygame.KEYDOWN, key=k) for k in f["down"]]
        return state_from_pygame(events, _Keys(f["keys"]), f["mouse_dx"])


def run(script, keep_frames=None, timing=None, level="facility"):
    digests = []

    def on_frame(screen):
        raw = _tobytes(screen, "RGB")
        if isinstance(keep_frames, dict) and len(digests) in keep_frames:
            keep_frames[len(digests)] = raw
        digests.append(hashlib.blake2b(raw, digest_size=16).digest())

    game = Game(GameConfig(), ROOT / "levels" / level, input_source=ScriptedInput(script),
                clock=FakeClock(), on_frame=on_frame)
    start = time.perf_counter()
    for _ in script:
        game.step()
    if timing is not None:
        timing["seconds"] = time.perf_counter() - start
    run.last_game = game
    return digests
