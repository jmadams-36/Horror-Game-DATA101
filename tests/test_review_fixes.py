"""Behaviour found missing by the final review."""
import copy
import math

import pytest

from conftest import make_station
from facility.ecs.components import Facing, Position
from facility.world.loader import LevelError, load_level
from facility.world.placements import read_placements
from helpers import (answer_door, face, npc_named, place, run, send, talk_to, tap,
                     wait_for_knock)
from test_placements import ENTITIES, make_level

ALWAYS = {"replace_base": 1.0, "replace_cap": 1.0, "frightened_line_chance": 0.0}


def walk_into_door_and_answer(sim):
    place(sim, 4.5, 24.5, angle=0.0)
    run(sim, 2.0, forward=True)                    # stops against the shut office door
    tap(sim, interact=True)


# ---- C1: the attack happens in front of the player, at a distance you can aim at
def test_attack_creature_stands_inside_the_office_away_from_the_player(root):
    sim = make_station(root, ALWAYS)
    send(sim, "Mara")
    wait_for_knock(sim)
    walk_into_door_and_answer(sim)
    assert sim.gameplay.dialogue.current is not None
    tap(sim, choice=3)
    attack = sim.gameplay.attack
    me = sim.registry.get(sim.player, Position)
    it = sim.registry.get(attack.creature, Position)
    assert attack.active and sim.gameplay.placements.in_office(it.x, it.y)
    assert math.hypot(it.x - me.x, it.y - me.y) >= 2.0
    spots = {(round(x, 3), round(y, 3)) for x, y, _ in attack.spots}
    assert len(spots) == 3                         # three separate places to aim at
    for i in range(3):
        x, y, _ = attack.spots[i]
        face(sim, x, y)
        tap(sim, fire=True)
    assert not attack.active and sim.gameplay.objectives.state == "playing"


def test_attack_never_collapses_when_answered_from_the_creature_tile(root):
    sim = make_station(root, ALWAYS)
    send(sim, "Mara")
    wait_for_knock(sim)
    answer_door(sim)
    tap(sim, choice=3)
    attack = sim.gameplay.attack
    me = sim.registry.get(sim.player, Position)
    for x, y, _ in attack.spots:
        assert math.hypot(x - me.x, y - me.y) >= 1.5
    face(sim, *attack.spots[0][:2])
    for _ in range(3):
        tap(sim, fire=True)                        # one aim cannot take all three
    assert sum(hit for *_, hit in attack.spots) == 1


def test_creature_hangs_behind_the_body(root):
    sim = make_station(root)
    place(sim, 4.0, 24.5, angle=0.0)
    from facility.systems.door_encounter import Visitor
    attack = sim.gameplay.attack
    attack.begin(Visitor(sim.gameplay.npcs.ids[0], "Mara", "x", imposter=True))
    me = sim.registry.get(sim.player, Position)
    body = sim.registry.get(attack._props[0], Position)
    lure = sim.registry.get(attack.creature, Position)
    assert math.hypot(lure.x - me.x, lure.y - me.y) > math.hypot(body.x - me.x, body.y - me.y)


# ---- I1: no leaving the office while someone is at the door; the gun stays inside
def test_cannot_send_anyone_out_while_someone_is_at_the_door(root):
    sim = make_station(root, ALWAYS)
    send(sim, "Mara")
    wait_for_knock(sim)
    tobin = npc_named(sim, "Tobin")
    talk_to(sim, "Tobin")
    tap(sim, choice=0)
    sim.gameplay.npcs.send(tobin)
    assert sim.gameplay.npcs.status(tobin) == "idle"
    office_door = sim.gameplay.door._door
    assert sim.registry.get(office_door, __import__("facility").ecs.components.Door).target == 0


def test_handgun_does_not_fire_outside_the_office(root):
    sim = make_station(root)
    from facility.systems.door_encounter import Visitor
    attack = sim.gameplay.attack
    place(sim, 4.0, 24.5, angle=0.0)
    attack.begin(Visitor(sim.gameplay.npcs.ids[0], "Mara", "x", imposter=True))
    place(sim, 9.0, 24.5)
    for i in range(3):
        face(sim, *attack.spots[i][:2])
        tap(sim, fire=True)
    assert attack.rounds_left == 6 and attack.active


def test_door_cannot_be_answered_from_the_hall(root):
    sim = make_station(root, ALWAYS)
    send(sim, "Mara")
    wait_for_knock(sim)
    place(sim, 8.4, 24.5)
    face(sim, 7.5, 24.5)
    tap(sim, interact=True)
    assert sim.gameplay.dialogue.current is None


# ---- re-graded M5: talking during the attack does not take your aim away
def test_npcs_do_not_talk_during_the_attack(root):
    sim = make_station(root)
    from facility.systems.door_encounter import Visitor
    sim.gameplay.attack.begin(Visitor(sim.gameplay.npcs.ids[0], "Mara", "x", imposter=True))
    talk_to(sim, "Elise")
    assert sim.gameplay.dialogue.current is None
    assert sim.gameplay.attack.active


# ---- I2: the door conversation closes when you walk away from the door
def test_door_box_closes_when_you_walk_away(root):
    sim = make_station(root, {"replace_base": 0.0, "replace_per_task": 0.0})
    send(sim, "Mara")
    wait_for_knock(sim)
    answer_door(sim)
    assert sim.gameplay.dialogue.current is not None
    place(sim, 2.5, 20.5)
    tap(sim)
    assert sim.gameplay.dialogue.current is None
    assert sim.gameplay.door.at_door is not None        # still knocking: answer again later
    answer_door(sim)
    assert sim.gameplay.dialogue.current is not None


# ---- I3: level data that would make the game unwinnable is rejected
def _with(index, **changes):
    es = copy.deepcopy(ENTITIES)
    es[index].update(changes)
    return es


BAD = {
    "duplicate task": (_with(1, tasks=["Mara a", "x", "y", "z", "w"]), "task"),
    "duplicate machine id": (_with(4, id="m1"), "m1"),
    "tasks as a string": (_with(0, tasks="abcde"), "Mara"),
    "office rect off the map": (_with(9, rect=[1, 1, 40, 5]), "office"),
    "short exit rect": (_with(10, rect=[12, 1]), "exit"),
    "npc outside the office": (_with(2, x=8.5, y=2.5), "Elise"),
}


@pytest.mark.parametrize("case", BAD)
def test_rejects_unwinnable_levels(root, tmp_path, case):
    entities, match = BAD[case]
    with pytest.raises(LevelError, match=match):
        read_placements(load_level(make_level(root, tmp_path, entities)))


def test_attack_turns_you_to_face_it_and_locks_the_door(root):
    from facility.ecs.components import Locked
    sim = make_station(root, ALWAYS)
    send(sim, "Mara")
    wait_for_knock(sim)
    walk_into_door_and_answer(sim)
    tap(sim, choice=3)
    attack = sim.gameplay.attack
    me = sim.registry.get(sim.player, Position)
    it = sim.registry.get(attack.creature, Position)
    facing = sim.registry.get(sim.player, Facing).angle
    off = abs((math.atan2(it.y - me.y, it.x - me.x) - facing + math.pi) % math.tau - math.pi)
    assert off < 0.05
    door = sim.gameplay.door._door
    assert sim.registry.has(door, Locked)
    tap(sim, interact=True)
    assert sim.registry.get(door, __import__("facility").ecs.components.Door).target == 0
    for i in range(3):
        face(sim, *attack.spots[i][:2])
        tap(sim, fire=True)
    assert not sim.registry.has(door, Locked)
