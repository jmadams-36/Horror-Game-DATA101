import math
import random

import pygame
import pytest

from facility.config import GameConfig
from facility.ecs.components import Door, Eye, Facing, Pickup, Position
from facility.events import DoorToggled, PickupCollected
from facility.input import InputState
from facility.simulation import Simulation
from facility.world.loader import load_level

DT = 0.016


class Keys:
    def __init__(self, *held):
        self.held = set(held)

    def __getitem__(self, k):
        return k in self.held


@pytest.fixture
def sim(root):
    return Simulation(GameConfig(), load_level(root / "levels" / "facility"), ["a", "b", "c"], random.Random(7))


def player(sim):
    return sim.registry.get(sim.player, Position)


def door_at(sim, tx, ty):
    return next(d for _, d in sim.registry.query(Door) if (d.tx, d.ty) == (tx, ty))


def test_walking_matches_the_original(sim, original):
    p = original.Player(*original.SPAWN)
    script = [(Keys(pygame.K_w), 0)] * 60 + [(Keys(pygame.K_w, pygame.K_d, pygame.K_LSHIFT), 4)] * 40 \
        + [(Keys(pygame.K_s, pygame.K_LEFT), -2)] * 30
    for keys, mdx in script:
        p.update(DT, keys, mdx)
        sim.step(DT, InputState(forward=keys[pygame.K_w], back=keys[pygame.K_s],
                                strafe_right=keys[pygame.K_d], sprint=keys[pygame.K_LSHIFT],
                                turn_left=keys[pygame.K_LEFT], mouse_dx=mdx))
    pos = player(sim)
    assert (pos.x, pos.y) == (p.x, p.y)
    assert sim.registry.get(sim.player, Facing).angle == p.angle
    assert sim.registry.get(sim.player, Eye).height == p.eye


def test_shut_door_blocks_until_opened(sim):
    for _ in range(200):
        sim.step(DT, InputState(forward=True))
    assert player(sim).y > 23.0                      # stopped outside the entrance
    sim.step(DT, InputState(interact=True))
    assert door_at(sim, 19, 22).target == 1 and door_at(sim, 20, 22).target == 1   # both leaves
    for _ in range(200):
        sim.step(DT, InputState(forward=True))
    assert player(sim).y < 22.0


def test_door_never_closes_on_the_player(sim):
    pos = player(sim)
    for _ in range(200):
        sim.step(DT, InputState(forward=True))
    sim.step(DT, InputState(interact=True))
    while pos.y > 22.5:
        sim.step(DT, InputState(forward=True))
    tile = (int(pos.x), int(pos.y))
    sim.step(DT, InputState(interact=True))          # try to close while standing in it
    for _ in range(100):
        sim.step(DT, InputState())
    assert door_at(sim, *tile).open == 1.0
    assert sim.window.door_open[sim.window.index(*tile)] == 1.0


def test_interaction_prompt_and_event(sim):
    events = []
    sim.bus.subscribe(DoorToggled, events.append)
    assert sim.interaction.prompt() is None
    for _ in range(200):
        sim.step(DT, InputState(forward=True))
    assert sim.interaction.prompt() == "[E] open door"
    sim.step(DT, InputState(interact=True))
    assert sim.interaction.prompt() == "[E] close door"
    assert [e.target for e in events] == [1, 1]


def test_pickups_match_the_original_and_collect(sim, original):
    theirs = original.place_orbs(["a", "b", "c"])
    mine = sim.registry.query(Pickup, Position)
    assert [(p.x, p.y, p.z) for _, _, p in mine] == [(o.x, o.y, o.floor) for o in theirs]
    assert sim.progress.total == len(theirs) == 20

    got = []
    sim.bus.subscribe(PickupCollected, got.append)
    e, _, target = mine[0]
    pos = player(sim)
    pos.x, pos.y = target.x + 0.3, target.y          # put the player next to it, same floor
    sim.spatial.move(sim.player, pos.x, pos.y)
    sim.window.center_on(pos.x, pos.y)
    sim.step(DT, InputState())
    assert [g.entity for g in got] == [e] and not sim.registry.alive(e)
    assert sim.progress.collected == 1


def test_pickup_on_another_floor_is_not_collected(sim):
    deck = next(p for _, _, p in sim.registry.query(Pickup, Position) if p.z == 0.4)
    pos = player(sim)
    pos.x, pos.y = deck.x, deck.y
    sim.spatial.move(sim.player, pos.x, pos.y)
    sim.queries.floor_height = lambda x, y: 0.0      # pretend the player is underneath
    sim.step(DT, InputState())
    assert sim.progress.collected == 0


def test_half_open_door_survives_a_window_rebuild(sim):
    door = door_at(sim, 25, 20)                      # closet door in the east wing
    door.target = 1
    sim.registry.add(next(e for e, d in sim.registry.query(Door) if d is door), door)   # re-register as moving
    for _ in range(10):
        sim.step(DT, InputState())
    half = door.open
    assert 0.0 < half < 1.0
    door.target = door.open                          # freeze it
    pos = player(sim)
    pos.x, pos.y = 33.0, 25.0                        # east yard: chunk (1, 0)
    sim.spatial.move(sim.player, pos.x, pos.y)
    sim.step(DT, InputState())
    assert sim.window.center == (1, 0)
    assert door.open == half
    assert sim.window.door_open[sim.window.index(25, 20)] == half


def _walk_off_the_deck(root, ledge_escape):
    from dataclasses import replace
    cfg = GameConfig()
    cfg = replace(cfg, world=replace(cfg.world, ledge_escape=ledge_escape))
    sim = Simulation(cfg, load_level(root / "levels" / "facility"), ["a"], random.Random(7))
    pos = player(sim)
    pos.x, pos.y = 16.5, 8.5                         # on the deck, facing its south edge
    sim.spatial.move(sim.player, pos.x, pos.y)
    sim.registry.get(sim.player, Facing).angle = math.pi / 2
    for _ in range(120):
        sim.step(DT, InputState(forward=True))
    return pos


def test_original_ledge_trap_is_preserved_by_default(root):
    pos = _walk_off_the_deck(root, ledge_escape=False)
    assert 9.0 <= pos.y < 9.2                        # dropped off the deck and cannot move again


def test_ledge_escape_lets_the_player_walk_clear(root):
    pos = _walk_off_the_deck(root, ledge_escape=True)
    assert pos.y > 11.0 and pos.z == 0.0


def test_movers_outside_the_active_window_wait(sim):
    from facility.ecs.components import Body, MoveIntent
    far = sim.registry.create(Position(500.5, 500.5), MoveIntent(0.1, 0.0), Body(0.2))
    sim.step(DT, InputState())
    pos = sim.registry.get(far, Position)
    assert (pos.x, pos.y) == (500.5, 500.5)
