import copy
import json

import pytest

from facility.config import GameConfig
from facility.world.loader import LevelError, load_level
from facility.world.placements import read_placements

GRID = [
    "11111111111111",
    "1....1.....1.1",
    "1....D.....D.1",
    "1....1.....1.1",
    "1....1.....1.1",
    "1....1.....1.1",
    "11111111111111",
]
TASKS = ["a", "b", "c", "d", "e"]
ENTITIES = (
    [{"type": "npc", "name": n, "x": 1.5, "y": y, "tasks": [f"{n} {t}" for t in TASKS]}
     for n, y in (("Mara", 1.5), ("Tobin", 3.5), ("Elise", 5.5))]
    + [{"type": "machine", "id": f"m{i}", "x": 7.5, "y": i + 0.5} for i in range(1, 6)]
    + [{"type": "checklist", "x": 9.5, "y": 1.5},
       {"type": "office", "rect": [1, 1, 4, 5], "door": [5, 2]},
       {"type": "exit", "door": [11, 2], "rect": [12, 1, 12, 5]},
       {"type": "waypoint", "x": 8.5, "y": 2.5},
       {"type": "waypoint", "x": 8.5, "y": 4.5}]
)


def make_level(root, tmp_path, entities, lighting=None):
    meta = json.loads((root / "levels" / "facility" / "level.json").read_text())
    meta.update(size=[14, 7], spawn={"x": 2.5, "y": 2.5}, pickup_zones=[])
    if entities is not None:
        meta["entities"] = entities
    if lighting:
        meta["lighting"] = lighting
    d = tmp_path / "lvl"
    (d / "chunks").mkdir(parents=True, exist_ok=True)
    (d / "level.json").write_text(json.dumps(meta))
    (d / "chunks" / "0_0.json").write_text(json.dumps({"rows": GRID}))
    return d


def test_defaults(root):
    g = GameConfig().gameplay
    assert g.npc_task_seconds == 45.0 and g.replace_cap == 0.5 and g.attack_rounds == 6
    level = load_level(root / "levels" / "facility")
    assert level.entities == [] and level.lighting == "fog"


def test_reads_all_placements(root, tmp_path):
    level = load_level(make_level(root, tmp_path, ENTITIES, "dark"))
    assert level.lighting == "dark"
    p = read_placements(level)
    assert [n.name for n in p.npcs] == ["Mara", "Tobin", "Elise"]
    assert all(len(n.tasks) == 5 for n in p.npcs)
    assert [m.id for m in p.machines] == ["m1", "m2", "m3", "m4", "m5"]
    assert p.checklist == (9.5, 1.5)
    assert p.office_door == (5, 2) and p.exit_door == (11, 2)
    assert p.in_office(1.5, 1.5) and p.in_office(4.9, 5.9)
    assert not p.in_office(5.5, 2.5)
    assert p.in_exit(12.5, 3.0) and not p.in_exit(10.5, 3.0)
    assert len(p.waypoints) == 2


def _without(kind):
    return [e for e in ENTITIES if e["type"] != kind]


def _edited(index, **changes):
    es = copy.deepcopy(ENTITIES)
    es[index].update(changes)
    return es


BAD = {
    "unknown type": (ENTITIES + [{"type": "turret", "x": 1.5, "y": 1.5}], "turret"),
    "two npcs": (ENTITIES[1:], "3 npc"),
    "npc with four tasks": (_edited(0, tasks=TASKS[:4]), "Mara"),
    "npc in a wall": (_edited(1, x=5.5, y=1.5), "Tobin"),
    "no office": (_without("office"), "office"),
    "no exit": (_without("exit"), "exit"),
    "one waypoint": (ENTITIES[:-1], "waypoint"),
    "office door is not a door": (_edited(9, door=[5, 3]), "office"),
    "four machines": ([e for e in ENTITIES if e.get("id") != "m5"], "5 machine"),
    "missing key": ([{"type": "checklist", "x": 9.5}] + _without("checklist"), "checklist"),
}


@pytest.mark.parametrize("case", BAD)
def test_rejects_bad_entities(root, tmp_path, case):
    entities, match = BAD[case]
    level = load_level(make_level(root, tmp_path, entities))
    with pytest.raises(LevelError, match=match):
        read_placements(level)
