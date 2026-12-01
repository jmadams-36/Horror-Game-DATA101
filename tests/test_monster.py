import math

import pytest

from facility.ecs.components import BeamOnly, Position, Sprite
from facility.events import GameLost, ImposterArrived, ImposterDismissed, NoiseMade
from helpers import DT, collect, door_at, npc_named, place, run, tap


@pytest.fixture
def sim(station):
    return station


def mpos(sim):
    return sim.registry.get(sim.gameplay.monster.body, Position)


def gap(sim):
    m, p = mpos(sim), sim.registry.get(sim.player, Position)
    return math.hypot(m.x - p.x, m.y - p.y)


def setup(sim, monster_at, player_at, light):
    place(sim, *player_at)
    sim.gameplay.monster.teleport(*monster_at)
    sim.gameplay.light.on = light


def test_starts_far_from_the_office_on_patrol(sim):
    monster = sim.gameplay.monster
    assert monster.state == "patrol"
    assert (mpos(sim).x, mpos(sim).y) in {(55.0, 9.0), (55.0, 39.0)}


def test_patrol_speed(sim):
    travelled, last = 0.0, (mpos(sim).x, mpos(sim).y)
    for _ in range(240):
        tap(sim)
        now = (mpos(sim).x, mpos(sim).y)
        travelled += math.hypot(now[0] - last[0], now[1] - last[1])
        last = now
    assert travelled == pytest.approx(6.0, abs=0.2)


def test_dark_player_is_ignored(sim):
    setup(sim, (20.5, 8.5), (25.5, 8.5), light=False)
    for _ in range(120):
        tap(sim)
        assert sim.gameplay.monster.state == "patrol"


def test_light_draws_it(sim):
    setup(sim, (20.5, 8.5), (25.5, 8.5), light=True)
    tap(sim)
    assert sim.gameplay.monster.state == "chase"
    before = gap(sim)
    run(sim, 1.0)
    assert gap(sim) == pytest.approx(before - 4.0, abs=0.2)


def test_out_of_range_or_behind_a_wall_is_ignored(sim):
    setup(sim, (20.5, 8.5), (32.0, 8.5), light=True)           # 11.5 tiles, clear line
    run(sim, 0.2)
    assert sim.gameplay.monster.state == "patrol"
    setup(sim, (9.0, 20.5), (20.5, 9.0), light=True)           # round the corner
    run(sim, 0.2)
    assert sim.gameplay.monster.state == "patrol"


def test_light_off_sends_it_to_last_seen_then_back_to_patrol(sim):
    setup(sim, (20.5, 8.5), (28.5, 8.5), light=True)
    run(sim, 0.5)
    sim.gameplay.light.on = False
    tap(sim)
    monster = sim.gameplay.monster
    assert monster.state == "investigate"
    assert monster.goal == pytest.approx((28.5, 8.5), abs=0.01)
    place(sim, 5.0, 22.5)                                      # the player slips away
    for _ in range(600):
        tap(sim)
        if monster.state == "patrol":
            break
    assert monster.state == "patrol"
    assert math.hypot(mpos(sim).x - 28.5, mpos(sim).y - 8.5) < 1.0


def test_chase_speed_is_between_walk_and_sprint(sim):
    move, chase = sim.config.movement, sim.config.gameplay.monster_chase_speed
    assert move.move_speed < chase < move.move_speed * move.sprint_mult
    setup(sim, (10.5, 9.0), (16.5, 9.0), light=True)
    place(sim, 16.5, 9.0, angle=0.0)
    before = gap(sim)
    run(sim, 3.0, forward=True, sprint=True)
    assert gap(sim) > before                                   # sprinting gets away
    run(sim, 12.0, forward=True)
    assert sim.gameplay.objectives.state == "lost"             # walking does not


def test_catch_loses(sim):
    lost = collect(sim, GameLost)
    setup(sim, (20.5, 8.5), (20.9, 8.5), light=False)
    tap(sim)
    assert lost == [GameLost("It caught you in the dark.")]


def test_no_catch_inside_the_office(sim):
    setup(sim, (6.4, 24.5), (6.0, 24.5), light=True)
    run(sim, 0.5)
    assert sim.gameplay.objectives.state == "playing"


def test_never_paths_into_the_office(sim):
    office = sim.gameplay.placements
    door, _ = door_at(sim, office.office_door)
    place(sim, 4.0, 24.5)
    sim.doors.set_target(door, 1)
    run(sim, 1.0)                                              # the door is fully open
    setup(sim, (9.0, 24.5), (4.0, 24.5), light=True)
    chased = False
    for _ in range(20 * 60):
        tap(sim)
        m = mpos(sim)
        chased = chased or sim.gameplay.monster.state == "chase"
        assert not office.in_office(m.x, m.y)
        assert (int(m.x), int(m.y)) != office.office_door
    assert chased and sim.gameplay.objectives.state == "playing"


def test_noise_draws_it_to_the_machine(sim):
    setup(sim, (20.5, 8.5), (5.0, 22.5), light=False)
    sim.bus.publish(NoiseMade(3.5, 8.5))
    monster = sim.gameplay.monster
    assert monster.state == "investigate"
    for _ in range(20 * 60):
        tap(sim)
        if monster.state != "investigate":
            break
    assert monster.state == "patrol"
    assert math.hypot(mpos(sim).x - 7.5, mpos(sim).y - 9.5) < 2.0   # outside the m1 door


def test_noise_does_not_break_a_chase(sim):
    setup(sim, (20.5, 8.5), (25.5, 8.5), light=True)
    tap(sim)
    sim.bus.publish(NoiseMade(3.5, 8.5))
    assert sim.gameplay.monster.state == "chase"


def test_no_route_keeps_patrolling(sim):
    setup(sim, (3.5, 9.5), (5.0, 22.5), light=False)           # shut inside machine room 1
    for _ in range(10 * 60):
        tap(sim)
        assert sim.gameplay.monster.state == "patrol"
        assert mpos(sim).x < 7.0
    sim.bus.publish(NoiseMade(60.5, 38.5))
    run(sim, 2.0)
    assert mpos(sim).x < 7.0


def waypoint_by(sim, pick):
    p = sim.gameplay.placements
    dx, dy = p.office_door[0] + 0.5, p.office_door[1] + 0.5
    return pick(p.waypoints, key=lambda w: math.hypot(w[0] - dx, w[1] - dy))


def test_absent_while_posing_and_back_after(sim):
    monster, tobin = sim.gameplay.monster, npc_named(sim, "Tobin")
    sim.bus.publish(ImposterArrived(tobin))
    assert monster.state == "absent"
    assert not sim.registry.has(monster.body, Position)
    assert not sim.registry.has(monster.creature, Position)
    place(sim, 55.0, 9.0)
    run(sim, 1.0)
    assert sim.gameplay.objectives.state == "playing"          # nothing there to catch you
    place(sim, 5.0, 22.5)
    sim.bus.publish(ImposterDismissed("sent_away"))
    assert monster.state == "patrol"
    assert (mpos(sim).x, mpos(sim).y) == waypoint_by(sim, min)
    assert sim.registry.get(monster.body, Sprite).surface == "npc:Tobin"
    sim.bus.publish(ImposterArrived(tobin))
    sim.bus.publish(ImposterDismissed("repelled"))
    assert (mpos(sim).x, mpos(sim).y) == waypoint_by(sim, max)


def test_creature_is_beam_only_and_follows_the_body(sim):
    monster = sim.gameplay.monster
    assert sim.registry.has(monster.creature, BeamOnly)
    assert not sim.registry.has(monster.body, BeamOnly)
    run(sim, 2.0)
    body, creature = mpos(sim), sim.registry.get(monster.creature, Position)
    assert (body.x, body.y) == (creature.x, creature.y)
