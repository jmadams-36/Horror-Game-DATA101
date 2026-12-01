import pytest

from conftest import make_station
from facility.ecs.components import BeamOnly, Position, Sprite
from facility.events import GameLost, ImposterDismissed
from facility.systems.door_encounter import Visitor
from helpers import collect, face, place, run, send, tap, wait_for_knock


@pytest.fixture
def sim(station):
    place(station, 4.0, 24.5, angle=0.0)
    return station


def begin(sim):
    sim.gameplay.attack.begin(Visitor(sim.gameplay.npcs.ids[0], "Mara", "Reset breaker C",
                                      imposter=True))
    return sim.gameplay.attack


def shoot(sim, index):
    x, y, _ = sim.gameplay.attack.spots[index]
    face(sim, x, y)
    tap(sim, fire=True)


def test_begin_sets_the_scene(sim):
    attack = begin(sim)
    assert attack.active and attack.time_left == 5.0 and attack.rounds_left == 6
    assert len(attack.spots) == 3 and not any(hit for _, _, hit in attack.spots)
    xs = sorted(y for _, y, _ in attack.spots)           # player looks east: spread runs north-south
    assert xs[1] - xs[0] == pytest.approx(0.35) and xs[2] - xs[1] == pytest.approx(0.35)
    creature = attack.creature
    pos = sim.registry.get(creature, Position)
    assert sim.gameplay.placements.in_office(pos.x, pos.y)
    assert sim.registry.has(creature, Sprite) and not sim.registry.has(creature, BeamOnly)


def test_three_hits_repel(sim):
    dismissed = collect(sim, ImposterDismissed)
    attack = begin(sim)
    creature = attack.creature
    for i in range(3):
        shoot(sim, i)
    assert not attack.active and dismissed == [ImposterDismissed("repelled")]
    assert sim.gameplay.objectives.state == "playing"
    assert not sim.registry.alive(creature) and attack.rounds_left == 3


def test_same_aim_cannot_hit_twice(sim):
    attack = begin(sim)
    for _ in range(3):
        shoot(sim, 1)
    assert [hit for _, _, hit in attack.spots] == [False, True, False]
    assert attack.rounds_left == 3 and attack.active


def test_timer_shrinks_and_floors(sim):
    limits = []
    for _ in range(5):
        attack = begin(sim)
        limits.append(attack.time_left)
        for i in range(3):
            shoot(sim, i)
    assert limits == [5.0, 4.0, 3.0, 2.0, 2.0]


def test_time_out_loses(sim):
    lost = collect(sim, GameLost)
    begin(sim)
    shoot(sim, 0)
    run(sim, 4.8)
    assert sim.gameplay.objectives.state == "playing"
    run(sim, 0.4)
    assert lost == [GameLost("It was never one of yours.")]


def test_six_misses_lose(sim):
    attack = begin(sim)
    face(sim, 2.5, 21.0)                                  # the far corner
    for _ in range(5):
        tap(sim, fire=True)
    assert attack.rounds_left == 1 and sim.gameplay.objectives.state == "playing"
    tap(sim, fire=True)
    assert attack.rounds_left == 0 and sim.gameplay.objectives.state == "lost"


def test_fire_without_attack_is_ignored(station):
    place(station, 20.0, 9.0)
    run(station, 1.0, fire=True)
    attack = station.gameplay.attack
    assert not attack.active and attack.rounds_left == 6
    assert station.gameplay.objectives.state == "playing"


def test_let_in_imposter_starts_attack(root):
    sim = make_station(root, {"replace_base": 1.0, "replace_cap": 1.0})
    send(sim, "Mara")
    wait_for_knock(sim)
    sim.gameplay.door.let_in()
    attack = sim.gameplay.attack
    assert attack.active and attack.times_let_in == 1
    for i in range(3):
        shoot(sim, i)
    assert sim.gameplay.door.monster_free and sim.gameplay.objectives.state == "playing"
