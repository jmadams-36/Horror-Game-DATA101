"""Shared helpers for driving the simulation in tests."""
import math

from facility.ecs.components import Door, Facing, Position
from facility.input import InputState

DT = 1 / 60


def run(sim, seconds, every=None, **inputs):
    """Step the simulation for `seconds`. Edge inputs (interact, fire, ...) given here are
    held every frame unless `every` is set, in which case they fire on every Nth frame."""
    steps = round(seconds / DT)
    held = {k: v for k, v in inputs.items() if k in HELD}
    edges = {k: v for k, v in inputs.items() if k not in HELD}
    for i in range(steps):
        fire = every is None or i % every == 0
        sim.step(DT, InputState(**held, **(edges if fire else {})))


HELD = {"forward", "back", "strafe_left", "strafe_right", "turn_left", "turn_right", "sprint"}


def tap(sim, **inputs):
    sim.step(DT, InputState(**inputs))


def place(sim, x, y, angle=None, entity=None):
    entity = sim.player if entity is None else entity
    pos = sim.registry.get(entity, Position)
    pos.x, pos.y = x, y
    sim.spatial.move(entity, x, y)
    if angle is not None:
        sim.registry.get(entity, Facing).angle = angle % math.tau


def face(sim, x, y):
    pos = sim.registry.get(sim.player, Position)
    sim.registry.get(sim.player, Facing).angle = math.atan2(y - pos.y, x - pos.x) % math.tau


def door_at(sim, tile):
    return next((e, d) for e, d in sim.registry.query(Door) if (d.tx, d.ty) == tuple(tile))


def collect(sim, event_type):
    seen = []
    sim.bus.subscribe(event_type, seen.append)
    return seen


def npc_named(sim, name):
    from facility.ecs.slots import Npc
    return next(e for e, n in sim.registry.query(Npc) if n.name == name)


def talk_to(sim, name):
    """Stand in the office facing the NPC and press E."""
    spot = next(s for s in sim.gameplay.placements.npcs if s.name == name)
    place(sim, spot.x + 1.5, spot.y)
    face(sim, spot.x, spot.y)
    tap(sim, interact=True)


def send(sim, name):
    npc = npc_named(sim, name)
    sim.gameplay.npcs.send(npc)
    return npc


def wait_for_knock(sim, limit=60.0):
    """Run until someone is at the door; returns the visitor."""
    waited = 0.0
    while sim.gameplay.door.at_door is None and waited < limit:
        run(sim, 0.1)
        waited += 0.1
    return sim.gameplay.door.at_door


def answer_door(sim):
    """Stand at the office door, face it and press E."""
    tx, ty = sim.gameplay.placements.office_door
    place(sim, tx - 0.5, ty + 0.5)
    face(sim, tx + 0.5, ty + 0.5)
    tap(sim, interact=True)


def set_replacement(sim, chance):
    """Force the chance that the next returning NPC is replaced (0.0 or 1.0)."""
    import dataclasses
    door = sim.gameplay.door
    door._cfg = dataclasses.replace(door._cfg, replace_base=chance, replace_per_task=0.0,
                                    replace_cap=chance)
