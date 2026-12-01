"""A world several times larger than the active window: streaming, the solid window edge and
the scrolling minimap must all hold up, and per-frame work must not depend on world size."""
import json
import shutil

import pytest

from facility.config import GameConfig
from facility.ecs.components import Door, Position
from facility.game import Game
from facility.input import InputState
from golden.scripted import FakeClock
from tools import level_tool

SIZE = 224          # 7 x 7 chunks; the window holds 3 x 3


@pytest.fixture
def big_level(root, tmp_path):
    dst = tmp_path / "big"
    shutil.copytree(root / "levels" / "facility", dst)
    rows = ["5" * SIZE]
    for y in range(1, SIZE - 1):
        row = ["," for _ in range(SIZE)]
        row[0] = row[-1] = "5"
        if y % 16 == 8:                              # a concrete wall with a door every 16 rows
            row[1:-1] = ["2"] * (SIZE - 2)
            row[40] = "D"
        rows.append("".join(row))
    rows.append("5" * SIZE)
    grid = tmp_path / "grid.txt"
    grid.write_text("\n".join(rows) + "\n")
    meta = json.loads((dst / "level.json").read_text())
    meta["spawn"] = {"x": 40.5, "y": 20.5, "angle_deg": 90}
    meta["pickup_zones"] = [{"rect": [30, 10, 50, 30], "count": 3}]
    (dst / "level.json").write_text(json.dumps(meta))
    level_tool.split(grid, dst)
    return dst


class Walker:
    """Walks forward, opening any shut door it meets."""
    game = None

    def poll(self):
        prompt = self.game.sim.interaction.prompt() if self.game else None
        return InputState(forward=True, sprint=True, interact=prompt == "[E] open door")


def make_game(level_dir):
    walker = Walker()
    game = walker.game = Game(GameConfig(), level_dir, input_source=walker, clock=FakeClock())
    return game


def test_walking_across_many_chunks(big_level):
    game = make_game(big_level)
    sim = game.sim
    assert sim.registry.count(Door) < 14 * 7         # only chunks that came into range are populated
    for _ in range(1500):
        assert game.step()
    pos = sim.registry.get(sim.player, Position)
    assert pos.y > 100                               # went through several doors and chunk borders
    win = sim.window
    assert win.center == (int(pos.x // 32), int(pos.y // 32))
    assert max(game._zbuf) <= win.w + win.h          # every ray ended inside the window
    assert len(sim.level._cache) <= 64               # chunk cache stays bounded


def test_door_state_outlives_its_chunk_leaving_the_window(big_level):
    game = make_game(big_level)
    sim = game.sim
    first = next(d for _, d in sim.registry.query(Door) if (d.tx, d.ty) == (40, 24))
    for _ in range(1500):
        game.step()
    assert not sim.window.contains(40, 24)
    assert first.open == 1.0                         # opened on the way through; still remembered
