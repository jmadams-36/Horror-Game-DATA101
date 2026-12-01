import pytest

from conftest import make_station
from facility.events import GameLost, ImposterArrived, ImposterDismissed, Notice, NpcDied
from facility.systems.door_encounter import FRIGHTENED_LINE
from helpers import (answer_door, collect, npc_named, run, send, set_replacement,
                     wait_for_knock)

ALWAYS = {"replace_base": 1.0, "replace_cap": 1.0, "frightened_line_chance": 0.0}
NEVER = {"replace_base": 0.0, "replace_per_task": 0.0, "frightened_line_chance": 0.0}
SCARED = {"replace_base": 0.0, "replace_per_task": 0.0, "frightened_line_chance": 1.0}


def knock_times(sim, count, limit=60.0):
    """Let each visitor in as they knock; returns the times they stepped up."""
    door, times, t0 = sim.gameplay.door, [], sim.time
    while len(times) < count and sim.time - t0 < limit:
        if door.at_door is not None:
            times.append(sim.time - t0)
            door.let_in()
        run(sim, 0.1)
    return times


def test_imposter_always_opens_frightened(root):
    sim = make_station(root, ALWAYS)
    arrived = collect(sim, ImposterArrived)
    mara = send(sim, "Mara")
    visitor = wait_for_knock(sim)
    assert visitor.imposter and visitor.name == "Mara" and 1 <= len(visitor.tells) <= 2
    assert arrived == [ImposterArrived(mara)]
    assert sim.gameplay.door.posing and not sim.gameplay.door.monster_free
    answer_door(sim)
    assert sim.gameplay.dialogue.current.text == FRIGHTENED_LINE


def test_no_replacement_at_zero(root):
    sim = make_station(root, NEVER)
    for name in ("Mara", "Tobin", "Elise"):
        send(sim, name)
    for _ in range(3):
        assert not wait_for_knock(sim).imposter
        sim.gameplay.door.let_in()
    assert sim.gameplay.door.monster_free


def test_only_one_at_a_time(root):
    sim = make_station(root, ALWAYS)
    for name in ("Mara", "Tobin", "Elise"):
        send(sim, name)
    assert wait_for_knock(sim).imposter
    run(sim, 30)
    door = sim.gameplay.door
    assert door.at_door.imposter                       # nobody else steps up meanwhile
    assert len(door.waiting) == 3 and not any(v.imposter for v in door.waiting)


def test_held_back_arrive_ten_seconds_apart(root):
    sim = make_station(root, ALWAYS)
    for name in ("Mara", "Tobin", "Elise"):
        send(sim, name)
    wait_for_knock(sim)
    run(sim, 5)
    set_replacement(sim, 0.0)
    sim.gameplay.door.send_away()
    times = knock_times(sim, 3)
    assert len(times) == 3
    assert [round(t / 10) * 10 for t in times] == [10, 20, 30]
    assert all(abs(t - want) < 0.3 for t, want in zip(times, (10, 20, 30)))
    assert sim.gameplay.board.npc_tasks_done == 3


def test_replaced_npc_returns_for_real_and_counts(root):
    sim = make_station(root, ALWAYS)
    dismissed = collect(sim, ImposterDismissed)
    mara = send(sim, "Mara")
    wait_for_knock(sim)
    sim.gameplay.door.send_away()
    assert dismissed == [ImposterDismissed("sent_away")]
    assert not sim.gameplay.door.posing and sim.gameplay.door.monster_free
    assert sim.gameplay.board.npc_tasks_done == 0 and sim.gameplay.npcs.status(mara) == "waiting"
    run(sim, 9.5)
    assert sim.gameplay.door.at_door is None
    real = wait_for_knock(sim, limit=1.0)
    assert real.name == "Mara" and not real.imposter    # not replaced twice for one return
    sim.gameplay.door.let_in()
    assert "Reset breaker C" in sim.gameplay.board.done


def test_frightened_real_npc_dies_and_tasks_move(root):
    sim = make_station(root, SCARED)
    died, notices = collect(sim, NpcDied), collect(sim, Notice)
    mara, tobin, elise = (npc_named(sim, n) for n in ("Mara", "Tobin", "Elise"))
    send(sim, "Mara")
    assert wait_for_knock(sim).frightened
    sim.gameplay.door.send_away()
    board = sim.gameplay.board
    assert sim.gameplay.npcs.status(mara) == "dead" and died == [NpcDied(mara)]
    assert "A scream in the hallway. Mara is gone." in [n.text for n in notices]
    assert board.remaining(mara) == [] and mara not in board.away
    assert (len(board.remaining(tobin)), len(board.remaining(elise))) == (8, 7)
    assert "Reset breaker C" in board.remaining(tobin)   # the job she was on moved too
    assert sim.gameplay.objectives.state == "playing"
    run(sim, 60)
    assert sim.gameplay.door.at_door is None             # the dead do not knock


def scare_off_everyone(sim, before_last=lambda: None):
    for name in ("Mara", "Tobin", "Elise"):
        send(sim, name)
    for i in range(3):
        wait_for_knock(sim)
        if i == 2:
            before_last()
        sim.gameplay.door.send_away()


def test_last_npc_dying_loses(root):
    sim = make_station(root, SCARED)
    lost = collect(sim, GameLost)
    scare_off_everyone(sim)
    assert lost == [GameLost("No one is left to finish the work.")]
    assert sim.gameplay.objectives.state == "lost"


def test_last_npc_dying_with_no_npc_tasks_left_does_not_lose(root):
    sim = make_station(root, SCARED)
    board = sim.gameplay.board
    scare_off_everyone(sim, lambda: [board.complete(t) for t in board.npc_task_names])
    assert sim.gameplay.npcs.living() == [] and sim.gameplay.objectives.state == "playing"


def test_sent_away_normal_npc_can_be_replaced_next_time(root):
    sim = make_station(root, NEVER)
    send(sim, "Mara")
    assert not wait_for_knock(sim).imposter
    sim.gameplay.door.send_away()
    set_replacement(sim, 1.0)
    run(sim, 44)
    assert wait_for_knock(sim).imposter


def test_letting_it_in_hands_over_and_holds_the_queue(root):
    sim = make_station(root, ALWAYS)
    let_in = []
    sim.gameplay.door.on_imposter_let_in = let_in.append
    for name in ("Mara", "Tobin"):
        send(sim, name)
    visitor = wait_for_knock(sim)
    set_replacement(sim, 0.0)
    sim.gameplay.door.let_in()
    assert let_in == [visitor] and sim.gameplay.board.npc_tasks_done == 0
    run(sim, 30)
    assert sim.gameplay.door.at_door is None             # nobody knocks during the attack
    sim.bus.publish(ImposterDismissed("repelled"))
    times = knock_times(sim, 2)
    assert len(times) == 2
    assert all(abs(t - want) < 0.3 for t, want in zip(times, (10, 20)))
