"""The restructured game must draw exactly what the original draws, frame for frame."""

from facility.events import ChunkChanged
from golden import capture_new, capture_original
from golden.scripted import demo_script, tour_script


def _compare(script):
    old = capture_original.run(script)
    new = capture_new.run(script)
    assert len(old) == len(new) == len(script)
    differing = [i for i, (a, b) in enumerate(zip(old, new)) if a != b]
    assert differing == [], f"{len(differing)} frames differ, first at {differing[0]}"
    return new


def test_keyboard_run_is_identical_to_the_original():
    frames = _compare(demo_script())
    assert len(set(frames)) > 500                    # the run really moved through the world


def test_full_tour_is_identical_to_the_original(root):
    """Doors, stairs, the deck, pickups, the minimap toggle and a chunk-border crossing."""
    script = tour_script(root / "levels" / "facility")
    frames = _compare(script)
    game = capture_new.run.last_game
    assert game.sim.progress.collected >= 6
    assert len(set(frames)) > len(script) * 0.9


def test_tour_crosses_a_chunk_border(root):
    import random

    from facility.config import GameConfig
    from facility.input import InputState
    from facility.simulation import Simulation
    from facility.world.loader import load_level
    import pygame

    sim = Simulation(GameConfig(), load_level(root / "levels" / "facility"), ["a"], random.Random(7))
    centers = []
    sim.bus.subscribe(ChunkChanged, lambda e: centers.append((e.cx, e.cy)))
    for f in tour_script(root / "levels" / "facility"):
        sim.step(0.016, InputState(forward=pygame.K_w in f["keys"], sprint=pygame.K_LSHIFT in f["keys"],
                                   mouse_dx=f["mouse_dx"], interact=pygame.K_e in f["down"]))
    assert (1, 0) in centers and centers[-1] == (0, 0)
