import pytest

from facility.config import WorldConfig
from facility.world.loader import load_level
from facility.world.placements import read_placements
from facility.world.queries import WorldQueries
from facility.world.tiles import KIND_WALL
from facility.world.window import ActiveWindow


@pytest.fixture(scope="module")
def level(root):
    return load_level(root / "levels" / "station")


def test_loads_and_places(level):
    p = read_placements(level)
    assert (level.width, level.height) == (64, 48)
    assert level.lighting == "dark" and level.zones == []
    assert level.spawn[:2] == (5.0, 22.5)
    assert (len(p.npcs), len(p.machines)) == (3, 5)
    names = [t for n in p.npcs for t in n.tasks]
    assert len(set(names)) == 15
    assert p.in_office(*level.spawn[:2])


def test_everything_is_reachable(level):
    p = read_placements(level)
    win = ActiveWindow(level)
    reach = WorldQueries(level, win, WorldConfig()).reachable_tiles(5, 22)
    points = [(n.x, n.y) for n in p.npcs] + [(m.x, m.y) for m in p.machines] \
        + [p.checklist] + list(p.waypoints) + [(p.exit_rect[0], p.exit_rect[1])]
    for x, y in points:
        assert (int(x), int(y)) in reach, (x, y)


def test_two_ways_round(level):
    blocked = {(24, 20), (25, 20)}
    seen, stack = {(9, 9)}, [(9, 9)]
    while stack:
        x, y = stack.pop()
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if (nx, ny) not in seen and (nx, ny) not in blocked \
                    and level.tile_at(nx, ny).kind != KIND_WALL:
                seen.add((nx, ny))
                stack.append((nx, ny))
    assert (55, 39) in seen and (25, 30) in seen


def test_fits_one_window(level):
    assert level.chunks_wide <= 2 and level.chunks_high <= 2
