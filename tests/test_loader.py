import json
import math
import shutil

import pytest

from facility.world.loader import LevelError, load_level
from facility.world.tiles import KIND_DOOR, KIND_OPEN, KIND_WALL
from tools import level_tool


@pytest.fixture
def level_dir(root, tmp_path):
    dst = tmp_path / "facility"
    shutil.copytree(root / "levels" / "facility", dst)
    return dst


def _edit_chunk(level_dir, name, fn):
    path = level_dir / "chunks" / name
    data = json.loads(path.read_text())
    fn(data["rows"])
    path.write_text(json.dumps(data))


def test_facility_level_loads(root):
    level = load_level(root / "levels" / "facility")
    assert (level.width, level.height) == (40, 30)
    assert level.spawn == (20.0, 27.0, -math.pi / 2)
    metal = level.tile_at(8, 5)
    assert metal.kind == KIND_WALL and metal.wall_tex == level.theme.texture_ids["metal"]
    deck = level.tile_at(15, 6)
    assert deck.kind == KIND_OPEN and deck.height == 0.4 and deck.roof
    assert level.tile_at(14, 10).kind == KIND_DOOR
    assert level.tile_at(35, 13).char == "5"           # second chunk
    assert len(level.zones) == 12 and level.zones[0].count == 3


def test_every_tile_matches_the_original(root, original):
    level = load_level(root / "levels" / "facility")
    for y in range(original.MAP_H):
        for x in range(original.MAP_W):
            i = y * original.MAP_W + x
            t = level.tile_at(x, y)
            assert t.char == original.CHAR[i]
            assert t.kind == original.KIND[i]
            if t.kind == KIND_WALL:
                assert t.wall_tex == original.WALLTEX[i] - 1   # ids are now 0-based
            else:
                assert (t.floor_id, t.height, bool(t.roof)) == (original.FID[i], original.FH[i], original.HC[i])


def test_outside_the_level_is_solid(root):
    level = load_level(root / "levels" / "facility")
    assert level.tile_at(-1, 3).solid and level.tile_at(40, 3).solid and level.tile_at(5, 30).solid
    assert level.chunk(-1, 0) is None and level.chunk(2, 0) is None


def test_unknown_tile_character_is_reported(level_dir):
    _edit_chunk(level_dir, "0_0.json", lambda rows: rows.__setitem__(3, rows[3][:4] + "?" + rows[3][5:]))
    with pytest.raises(LevelError, match=r"unknown tile '\?' at column 4, row 3"):
        load_level(level_dir)


def test_missing_chunk_is_reported(level_dir):
    (level_dir / "chunks" / "1_0.json").unlink()
    with pytest.raises(LevelError, match="chunk 1_0 .* is missing"):
        load_level(level_dir)


def test_ragged_row_is_reported(level_dir):
    _edit_chunk(level_dir, "0_0.json", lambda rows: rows.__setitem__(7, rows[7][:-1]))
    with pytest.raises(LevelError, match="row 7 has length 31, expected 32"):
        load_level(level_dir)


def test_spawn_in_a_wall_is_reported(level_dir):
    meta = json.loads((level_dir / "level.json").read_text())
    meta["spawn"]["y"] = 29.5
    (level_dir / "level.json").write_text(json.dumps(meta))
    with pytest.raises(LevelError, match="spawn"):
        load_level(level_dir)


def test_open_border_is_reported(level_dir):
    _edit_chunk(level_dir, "0_0.json", lambda rows: rows.__setitem__(0, "," + rows[0][1:]))
    with pytest.raises(LevelError, match=r"border must be solid.*\(0, 0\)"):
        load_level(level_dir)


def test_split_then_join_round_trips(level_dir, tmp_path, original):
    grid = tmp_path / "grid.txt"
    level_tool.join(level_dir, grid)
    assert grid.read_text().splitlines() == original.LEVEL
    assert level_tool.split(grid, level_dir) == (40, 30)
    level_tool.join(level_dir, tmp_path / "again.txt")
    assert (tmp_path / "again.txt").read_text() == grid.read_text()
