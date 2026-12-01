"""Run the untouched original game headless under scripted input and hash every frame."""
from __future__ import annotations

import hashlib
import importlib.util
import os
import time
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame  # noqa: E402

from golden.scripted import FakeClock  # noqa: E402

ORIGINAL = Path(__file__).resolve().parents[2] / "raycaster_game_facility.py"


_tobytes = getattr(pygame.image, "tobytes", None) or pygame.image.tostring


class _Done(Exception):
    pass


class _Keys:
    def __init__(self, held):
        self._held = held

    def __getitem__(self, key):
        return key in self._held


def run(script, keep_frames=(), timing=None):
    """Returns one digest per frame. If keep_frames is a dict keyed by frame index, the raw
    RGB bytes of those frames are stored into it."""
    spec = importlib.util.spec_from_file_location("original_game_run", ORIGINAL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    state = {"i": 0, "t0": None}
    digests = []
    saved = (pygame.time.Clock, pygame.event.get, pygame.key.get_pressed,
             pygame.mouse.get_rel, pygame.display.flip, pygame.quit)

    def cur():
        return script[min(state["i"], len(script) - 1)]

    def fake_events():
        return [pygame.event.Event(pygame.KEYDOWN, key=k) for k in cur()["down"]]

    def fake_flip():
        surf = pygame.display.get_surface()
        raw = _tobytes(surf, "RGB")
        digests.append(hashlib.blake2b(raw, digest_size=16).digest())
        if isinstance(keep_frames, dict) and state["i"] in keep_frames:
            keep_frames[state["i"]] = raw
        state["i"] += 1
        if state["i"] >= len(script):
            raise _Done

    pygame.time.Clock = FakeClock
    pygame.event.get = fake_events
    pygame.key.get_pressed = lambda: _Keys(cur()["keys"])
    pygame.mouse.get_rel = lambda: (cur()["mouse_dx"], 0)
    pygame.display.flip = fake_flip
    pygame.quit = lambda: None
    start = time.perf_counter()
    try:
        mod.main()
    except _Done:
        pass
    finally:
        (pygame.time.Clock, pygame.event.get, pygame.key.get_pressed,
         pygame.mouse.get_rel, pygame.display.flip, pygame.quit) = saved
    if timing is not None:
        timing["seconds"] = time.perf_counter() - start
    return digests
