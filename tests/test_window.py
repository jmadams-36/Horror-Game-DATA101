import pytest

from facility.config import WorldConfig
from facility.world.loader import load_level
from facility.world.queries import WorldQueries
from facility.world.tiles import KIND_WALL
from facility.world.window import ActiveWindow


@pytest.fixture
def level(root):
    return load_level(root / "levels" / "facility")


@pytest.mark.parametrize("focus", [(20.0, 27.0), (33.0, 10.0)])
def test_window_matches_original_arrays(level, original, focus):
    win = ActiveWindow(level)
    assert win.center_on(*focus)
    assert (win.w, win.h) == (96, 96)
    for y in range(original.MAP_H):
        for x in range(original.MAP_W):
            i, j = y * original.MAP_W + x, win.index(x, y)
            assert win.kind[j] == original.KIND[i]
            if original.KIND[i] == 1:
                assert win.wall_tex[j] == original.WALLTEX[i] - 1
            else:
                assert win.floor_id[j] == original.FID[i]
                assert win.height[j] == original.FH[i]
                assert bool(win.roof[j]) == original.HC[i]


def test_states_group_tiles_exactly_like_the_original(level, original):
    win = ActiveWindow(level)
    win.center_on(20.0, 27.0)
    pairs = {(original.STATE[y * 40 + x], win.state[win.index(x, y)])
             for y in range(30) for x in range(40) if original.KIND[y * 40 + x] != 1}
    assert len(pairs) == len({a for a, _ in pairs}) == len({b for _, b in pairs})


def test_rebuilds_only_on_chunk_change(level):
    win = ActiveWindow(level)
    assert win.center_on(20.0, 27.0)
    assert not win.center_on(31.9, 3.0)
    assert win.center_on(32.0, 3.0)
    assert (win.ox, win.oy) == (0, -32)
    assert win.chunks() == [(0, 0), (1, 0)]


def test_outer_ring_is_always_solid(level):
    win = ActiveWindow(level, radius=0)        # a 32x32 window cuts through the open yard
    win.center_on(20.0, 27.0)
    for x in range(32):
        assert win.kind[win.index(x, 0)] == KIND_WALL
        assert win.kind[win.index(31, x)] == KIND_WALL
    assert win.wall_tex[win.index(31, 3)] == level.theme.texture_ids["hedge"]


def test_blocked_matches_original(level, original):
    win = ActiveWindow(level)
    win.center_on(20.0, 27.0)
    q = WorldQueries(level, win, WorldConfig())
    p = original.Player(*original.SPAWN)
    for fy in range(5, 115):
        for fx in range(5, 155):
            x, y = fx * 0.25 + 0.01, fy * 0.25 + 0.01
            if original.KIND[int(y) * 40 + int(x)] == 1:
                continue
            p.x, p.y = x, y
            for dx, dy in ((0.21, 0.0), (0.0, -0.21), (-0.3, 0.3)):
                assert q.blocked(x + dx, y + dy, x, y, 0.2) == p.blocked(x + dx, y + dy), (x, y, dx, dy)


def test_reachable_matches_original(level, original):
    win = ActiveWindow(level)
    win.center_on(20.0, 27.0)
    q = WorldQueries(level, win, WorldConfig())
    mine, theirs = q.reachable_tiles(20, 27), original.reachable_tiles(20, 27)
    assert mine == theirs and list(mine) == list(theirs)      # same order: pickup placement depends on it


def test_line_of_sight(level):
    win = ActiveWindow(level)
    win.center_on(20.0, 27.0)
    q = WorldQueries(level, win, WorldConfig())
    assert q.line_of_sight(20.0, 27.0, 20.0, 23.5)            # up the path
    assert not q.line_of_sight(20.0, 27.0, 20.0, 20.5)        # shut entrance door in the way
    assert not q.line_of_sight(4.5, 10.5, 10.5, 10.5)         # through the metal outer wall
    win.door_open[win.index(19, 22)] = 1.0
    assert q.line_of_sight(19.5, 27.0, 19.5, 20.5)
