import random

import pytest

from conftest import make_station
from facility.ecs.components import Interactable, Position
from facility.events import Notice
from facility.systems.door_encounter import FRIGHTENED_LINE
from helpers import (answer_door, collect, door_at, npc_named, place, run, send, tap,
                     wait_for_knock)

KNOCK = "Someone is knocking at the office door."


@pytest.fixture
def sim(root):
    return make_station(root, {"frightened_line_chance": 0.0, "replace_base": 0.0,
                               "replace_per_task": 0.0})


def test_knock_after_trip(sim):
    notices = collect(sim, Notice)
    send(sim, "Mara")
    run(sim, 44.5)
    assert sim.gameplay.door.at_door is None
    run(sim, 1.5)
    assert sim.gameplay.door.at_door.name == "Mara"
    assert [n.text for n in notices].count(KNOCK) == 1
    run(sim, 8.5)
    assert [n.text for n in notices].count(KNOCK) == 2          # it repeats


def test_no_knock_while_outside_or_door_open(sim):
    door = sim.gameplay.door
    office_door, _ = door_at(sim, sim.gameplay.placements.office_door)
    send(sim, "Mara")
    run(sim, 8)
    place(sim, 20.0, 9.0)
    run(sim, 52)
    assert door.at_door is None and len(door.waiting) == 1
    place(sim, 5.0, 22.5)
    sim.doors.set_target(office_door, 1)
    run(sim, 3)
    assert door.at_door is None and len(door.waiting) == 1
    sim.doors.set_target(office_door, 0)
    run(sim, 1.0)
    assert door.at_door is not None and door.waiting == []


def test_office_door_cannot_be_opened_during_a_knock(sim):
    send(sim, "Mara")
    wait_for_knock(sim)
    office_door, d = door_at(sim, sim.gameplay.placements.office_door)
    assert sim.registry.get(office_door, Interactable).kind == "office_door"
    answer_door(sim)
    box = sim.gameplay.dialogue.current
    assert box.options == ["Who is it?", "What were you doing?", "Say that again.",
                           "Let them in", "Send them away"]
    assert box.text == "It's Mara. Job's done, open up." or box.text == "Mara here. All finished."
    assert box.speaker != "Mara"                     # the door does not tell you who it is
    run(sim, 1.0)
    assert d.target == 0 and d.open == 0.0


def test_answers(sim):
    send(sim, "Mara")
    wait_for_knock(sim)
    door = sim.gameplay.door
    assert door.ask("who") == "It's Mara."
    assert door.ask("again") == "It's Mara."
    assert door.ask("task") == "I was on: Reset breaker C."
    assert door.ask("again") == "I was on: Reset breaker C."


def test_questions_through_the_text_box(sim):
    send(sim, "Mara")
    wait_for_knock(sim)
    answer_door(sim)
    tap(sim, choice=0)
    assert sim.gameplay.dialogue.current.text == "It's Mara."
    tap(sim, choice=1)
    assert sim.gameplay.dialogue.current.text == "I was on: Reset breaker C."
    tap(sim, choice=3)
    assert sim.gameplay.dialogue.current is None and sim.gameplay.door.at_door is None


def test_let_in_counts(sim):
    mara = send(sim, "Mara")
    wait_for_knock(sim)
    sim.gameplay.door.let_in()
    assert "Reset breaker C" in sim.gameplay.board.done
    assert sim.gameplay.npcs.status(mara) == "idle"
    pos = sim.registry.get(mara, Position)
    assert (pos.x, pos.y) == (3.0, 21.5)
    assert sim.gameplay.door.at_door is None
    office_door, _ = door_at(sim, sim.gameplay.placements.office_door)
    assert sim.registry.get(office_door, Interactable).kind == "door"
    assert sim.gameplay.board.remaining(mara)[0] == "Drain pump 2"


def test_send_away_normal_greeting(sim):
    mara = send(sim, "Mara")
    wait_for_knock(sim)
    sim.gameplay.door.send_away()
    assert "Reset breaker C" not in sim.gameplay.board.done
    assert sim.gameplay.npcs.status(mara) == "away"
    run(sim, 44.0)
    assert sim.gameplay.door.at_door is None
    run(sim, 1.5)
    assert sim.gameplay.door.at_door.name == "Mara"


def test_one_at_a_time(sim):
    for name in ("Mara", "Tobin", "Elise"):
        send(sim, name)
    wait_for_knock(sim)
    door = sim.gameplay.door
    assert len(door.waiting) == 2
    first = door.at_door.name
    door.let_in()
    run(sim, 1.8)
    assert door.at_door is None
    run(sim, 0.4)
    assert door.at_door is not None and door.at_door.name != first


def test_frightened_rate(root):
    sim = make_station(root, {"replace_base": 0.0, "replace_per_task": 0.0}, seed=11)
    door, mara = sim.gameplay.door, npc_named(sim, "Mara")
    frightened = 0
    for _ in range(3000):
        door.arrive(mara, "Reset breaker C")
        door.update(3.0)
        frightened += door.at_door.frightened
        door.let_in()
    assert 0.30 < frightened / 3000 < 0.36


def test_always_frightened_at_chance_one(root):
    sim = make_station(root, {"frightened_line_chance": 1.0, "replace_base": 0.0,
                              "replace_per_task": 0.0})
    send(sim, "Mara")
    wait_for_knock(sim)
    answer_door(sim)
    assert sim.gameplay.dialogue.current.text == FRIGHTENED_LINE


def test_full_run_wins(sim):
    game = sim.gameplay
    while game.board.npc_tasks_left:
        for npc in game.npcs.ids:
            game.npcs.send(npc)
        run(sim, 45.5)
        while game.board.away:
            if game.door.at_door is not None:
                game.door.let_in()
            run(sim, 0.5)
    assert game.board.npc_tasks_done == 15
    for task_id in game.board.other_ids:
        game.board.complete(task_id)
    place(sim, 55.5, 24.5, angle=0.0)
    tap(sim, interact=True)
    run(sim, 3.0, forward=True)
    assert game.objectives.state == "won"
