"""Adds the game rules to a Simulation. Runs only for levels that list `entities`.

Each rule is its own system under facility/systems/; this module is the one place that
knows all of them and wires them together.
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Any, Callable

from .systems.attack import AttackSystem
from .systems.dialogue import DialogueSystem
from .systems.door_encounter import OFFICE_DOOR_KIND, DoorEncounterSystem
from .systems.light import LightState, LightSystem
from .systems.machines import CHECKLIST_KIND, MACHINE_KIND, MachineSystem
from .systems.monster import MonsterSystem
from .systems.npc_tasks import NPC_KIND, NpcTaskSystem
from .systems.objectives import Notices, Objectives, TaskBoard
from .world.placements import Placements, read_placements


@dataclass
class Gameplay:
    placements: Placements
    light: LightState
    board: TaskBoard
    objectives: Objectives
    notices: Notices
    dialogue: Any = None
    npcs: Any = None
    door: Any = None
    machines: Any = None
    attack: Any = None
    monster: Any = None


def install_gameplay(sim, sprite_for: Callable[[str], Any], rng: random.Random) -> Gameplay:
    cfg = sim.config.gameplay
    registry, bus, player = sim.registry, sim.bus, sim.player
    placements = read_placements(sim.level)
    get_input = lambda: sim.input

    light = LightState()
    dialogue = DialogueSystem(registry, player, get_input, cfg)
    npcs = NpcTaskSystem(registry, sim.spatial, bus, sim.level, placements, dialogue,
                         sim.doors.set_target, cfg, sprite_for)
    board = TaskBoard(bus, {npc: list(spot.tasks) for npc, spot in zip(npcs.ids, placements.npcs)},
                      [m.id for m in placements.machines])
    npcs.board = board
    objectives = Objectives(bus, registry, player, placements, board)
    notices = Notices(bus, cfg.notice_seconds)
    game = Gameplay(placements, light, board, objectives, notices, dialogue=dialogue, npcs=npcs)

    game.door = door = DoorEncounterSystem(registry, bus, board, placements, dialogue, npcs,
                                           player, cfg, rng)
    npcs.on_return = door.arrive

    game.machines = machines = MachineSystem(registry, bus, board, placements, player, cfg,
                                             rng, sprite_for)

    game.attack = attack = AttackSystem(registry, bus, placements, player, get_input, cfg,
                                        sprite_for)
    door.on_imposter_let_in = attack.begin
    npcs.busy = lambda: door.at_door is not None or attack.active

    game.monster = monster = MonsterSystem(
        registry, sim.spatial, bus, sim.queries, sim.window, sim.level, placements, player,
        light, cfg, sim.config.movement.move_speed, sim.config.world.door_pass_open, rng,
        sprite_for, npcs.name)

    sim.interaction.register(NPC_KIND, npcs)
    sim.interaction.register(MACHINE_KIND, machines)
    sim.interaction.register(CHECKLIST_KIND, machines)
    sim.interaction.register(OFFICE_DOOR_KIND, door)

    sim.add_system(dialogue)
    sim.add_system(LightSystem(registry, player, placements, get_input, light))
    sim.add_system(npcs)
    sim.add_system(door)
    sim.add_system(machines)
    sim.add_system(attack)
    sim.add_system(monster)
    sim.add_system(notices)
    sim.add_system(objectives)
    return game
