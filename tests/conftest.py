import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import pygame  # noqa: E402
import pytest  # noqa: E402


@pytest.fixture(scope="session")
def root():
    return ROOT


@pytest.fixture(scope="session")
def display():
    pygame.init()
    screen = pygame.display.set_mode((960, 600))
    yield screen


@pytest.fixture(scope="session")
def original():
    """The untouched single-file game, imported (not run) as the behaviour reference."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("original_game", ROOT / "raycaster_game_facility.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def make_station(root, gameplay=None, seed=1):
    """A headless game on the station level; `gameplay` overrides GameplayConfig fields."""
    import dataclasses
    import random

    from facility.config import GameConfig
    from facility.simulation import Simulation
    from facility.world.loader import load_level
    config = GameConfig()
    if gameplay:
        config = dataclasses.replace(config, gameplay=dataclasses.replace(config.gameplay, **gameplay))
    return Simulation(config, load_level(root / "levels" / "station"), [], random.Random(7),
                      gameplay_rng=random.Random(seed))


@pytest.fixture
def station(root):
    return make_station(root)
