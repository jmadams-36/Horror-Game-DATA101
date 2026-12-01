"""The placed things of a gameplay level, read from the `entities` list in level.json:

    {"type": "npc", "name": "Mara", "x": 3.0, "y": 21.5, "tasks": [five task names]}
    {"type": "machine", "id": "m1", "x": 3.5, "y": 8.5}
    {"type": "checklist", "x": 33.0, "y": 3.5}
    {"type": "office", "rect": [x0, y0, x1, y1], "door": [tx, ty]}
    {"type": "exit", "door": [tx, ty], "rect": [x0, y0, x1, y1]}
    {"type": "waypoint", "x": 9.0, "y": 9.0}

Rects are inclusive tile rectangles.
"""
from __future__ import annotations

from dataclasses import dataclass

from .level import Level, LevelError
from .tiles import KIND_DOOR, KIND_OPEN

NPC_COUNT = 3
TASKS_PER_NPC = 5
MACHINE_COUNT = 5
TYPES = ("npc", "machine", "checklist", "office", "exit", "waypoint")

Rect = tuple[int, int, int, int]


@dataclass(frozen=True)
class NpcSpot:
    name: str
    x: float
    y: float
    tasks: tuple[str, ...]


@dataclass(frozen=True)
class MachineSpot:
    id: str
    x: float
    y: float


def _inside(rect: Rect, x: float, y: float) -> bool:
    return rect[0] <= int(x) <= rect[2] and rect[1] <= int(y) <= rect[3]


@dataclass(frozen=True)
class Placements:
    npcs: tuple[NpcSpot, ...]
    machines: tuple[MachineSpot, ...]
    checklist: tuple[float, float]
    office_rect: Rect
    office_door: tuple[int, int]
    exit_door: tuple[int, int]
    exit_rect: Rect
    waypoints: tuple[tuple[float, float], ...]

    def in_office(self, x: float, y: float) -> bool:
        return _inside(self.office_rect, x, y)

    def in_exit(self, x: float, y: float) -> bool:
        return _inside(self.exit_rect, x, y)


def read_placements(level: Level) -> Placements:
    by_type: dict[str, list[dict]] = {t: [] for t in TYPES}
    for entity in level.entities:
        kind = entity.get("type") if isinstance(entity, dict) else None
        if kind not in by_type:
            raise LevelError(f"entities: unknown type {kind!r} (expected one of {', '.join(TYPES)})")
        by_type[kind].append(entity)

    def point(entity: dict, label: str) -> tuple[float, float]:
        x, y = float(entity["x"]), float(entity["y"])
        if level.tile_at(int(x), int(y)).kind != KIND_OPEN:
            raise LevelError(f"entities: {label} at ({x}, {y}) is not on an open floor tile")
        return x, y

    def door(entity: dict, label: str) -> tuple[int, int]:
        tx, ty = (int(v) for v in entity["door"])
        if level.tile_at(tx, ty).kind != KIND_DOOR:
            raise LevelError(f"entities: {label} door ({tx}, {ty}) is not a door tile")
        return tx, ty

    def only(kind: str) -> dict:
        found = by_type[kind]
        if len(found) != 1:
            raise LevelError(f"entities: need exactly one {kind}, found {len(found)}")
        return found[0]

    def rect(entity: dict, label: str) -> Rect:
        values = entity["rect"]
        if not isinstance(values, (list, tuple)) or len(values) != 4:
            raise LevelError(f"entities: {label} rect must be [x0, y0, x1, y1]")
        x0, y0, x1, y1 = (int(v) for v in values)
        if not (0 <= x0 <= x1 < level.width and 0 <= y0 <= y1 < level.height):
            raise LevelError(f"entities: {label} rect {values} is not inside the map")
        return x0, y0, x1, y1

    try:
        office, exit_ = only("office"), only("exit")
        office_rect, exit_rect = rect(office, "office"), rect(exit_, "exit")
        if len(by_type["npc"]) != NPC_COUNT:
            raise LevelError(f"entities: need exactly {NPC_COUNT} npc entries, "
                             f"found {len(by_type['npc'])}")
        npcs = []
        for e in by_type["npc"]:
            name = str(e["name"])
            if not isinstance(e["tasks"], list) or not all(isinstance(t, str) for t in e["tasks"]):
                raise LevelError(f"entities: npc {name} tasks must be a list of names")
            tasks = tuple(e["tasks"])
            if len(tasks) != TASKS_PER_NPC:
                raise LevelError(f"entities: npc {name} needs {TASKS_PER_NPC} tasks, has {len(tasks)}")
            spot = NpcSpot(name, *point(e, f"npc {name}"), tasks)
            if not _inside(office_rect, spot.x, spot.y):
                raise LevelError(f"entities: npc {name} must start inside the office")
            npcs.append(spot)
        all_tasks = [t for n in npcs for t in n.tasks]
        repeated = sorted({t for t in all_tasks if all_tasks.count(t) > 1})
        if repeated:
            raise LevelError(f"entities: task names must be unique; repeated: {', '.join(repeated)}")
        if len(by_type["machine"]) != MACHINE_COUNT:
            raise LevelError(f"entities: need exactly {MACHINE_COUNT} machine entries, "
                             f"found {len(by_type['machine'])}")
        machines = tuple(MachineSpot(str(e["id"]), *point(e, f"machine {e['id']}"))
                         for e in by_type["machine"])
        ids = [m.id for m in machines]
        repeated = sorted({m for m in ids if ids.count(m) > 1})
        if repeated:
            raise LevelError(f"entities: machine ids must be unique; repeated: {', '.join(repeated)}")
        checklist = point(only("checklist"), "checklist")
        if len(by_type["waypoint"]) < 2:
            raise LevelError("entities: need at least 2 waypoint entries for the patrol")
        return Placements(
            npcs=tuple(npcs), machines=machines, checklist=checklist,
            office_rect=office_rect,
            office_door=door(office, "office"),
            exit_door=door(exit_, "exit"),
            exit_rect=exit_rect,
            waypoints=tuple(point(e, "waypoint") for e in by_type["waypoint"]))
    except (KeyError, TypeError, ValueError) as err:
        if isinstance(err, LevelError):
            raise
        culprit = next((t for t in TYPES for e in by_type[t]
                        if not _complete(t, e)), "entity")
        raise LevelError(f"entities: a {culprit} entry is missing or has a bad {err}") from None


_REQUIRED = {"npc": ("name", "x", "y", "tasks"), "machine": ("id", "x", "y"),
             "checklist": ("x", "y"), "office": ("rect", "door"), "exit": ("door", "rect"),
             "waypoint": ("x", "y")}


def _complete(kind: str, entity: dict) -> bool:
    return all(key in entity for key in _REQUIRED[kind])
