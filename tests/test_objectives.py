import random

from facility.config import GameConfig
from facility.ecs.components import Locked, Position
from facility.events import AllTasksCompleted, EventBus, GameLost, GameWon, Notice
from facility.game import Game
from facility.input import InputState
from facility.simulation import Simulation
from facility.systems.objectives import TaskBoard
from facility.world.loader import load_level
from golden.scripted import FakeClock
from helpers import collect, door_at, place, run, tap


def test_old_level_has_no_gameplay(root):
    sim = Simulation(GameConfig(), load_level(root / "levels" / "facility"), ["a"], random.Random(7))
    assert sim.gameplay is None


def test_board_counts(station):
    board = station.gameplay.board
    assert board.total == 21 and board.left == 21 and board.npc_tasks_done == 0
    assert len(board.all_ids) == 21 and "inventory" in board.all_ids and "machine:m3" in board.all_ids


def finish_everything(sim):
    for task_id in sim.gameplay.board.all_ids:
        sim.gameplay.board.complete(task_id)


def test_exit_is_locked_then_opens(station):
    done, notices = collect(station, AllTasksCompleted), collect(station, Notice)
    exit_door, _ = door_at(station, station.gameplay.placements.exit_door)
    assert station.registry.has(exit_door, Locked)
    ids = station.gameplay.board.all_ids
    for task_id in ids[:-1]:
        station.gameplay.board.complete(task_id)
    assert station.registry.has(exit_door, Locked) and done == []
    station.gameplay.board.complete(ids[-1])
    station.gameplay.board.complete(ids[-1])          # completing twice changes nothing
    assert not station.registry.has(exit_door, Locked)
    assert len(done) == 1 and station.gameplay.board.left == 0
    assert [n.text for n in notices] == ["The exit is unlocked."]


def test_locked_exit_blocks_walking(station):
    place(station, 55.5, 24.5, angle=0.0)
    run(station, 5.0, every=10, forward=True, interact=True)
    assert station.registry.get(station.player, Position).x < 56
    assert station.gameplay.objectives.state == "playing"


def test_walking_into_the_exit_wins(station):
    won = collect(station, GameWon)
    finish_everything(station)
    place(station, 55.5, 24.5, angle=0.0)
    tap(station, interact=True)
    run(station, 3.0, forward=True)
    assert station.gameplay.objectives.state == "won" and len(won) == 1


def test_frozen_after_loss(station):
    station.bus.publish(GameLost("x"))
    before = station.registry.get(station.player, Position).x
    run(station, 1.0, forward=True)
    assert station.gameplay.objectives.state == "lost"
    assert station.gameplay.objectives.reason == "x"
    assert station.registry.get(station.player, Position).x == before


def test_notices_expire(station):
    station.bus.publish(Notice("hello"))
    assert station.gameplay.notices.current() == ["hello"]
    run(station, GameConfig().gameplay.notice_seconds + 0.1)
    assert station.gameplay.notices.current() == []


def test_reassign():
    board = TaskBoard(EventBus(), {1: ["a", "b"], 2: ["c", "d", "e", "f"], 3: ["x", "y", "z"]}, [])
    board.reassign(3, [1, 2])
    assert board.remaining(1) == ["a", "b", "x", "y", "z"]      # 2->3->4, then the tie goes to 1
    assert board.remaining(2) == ["c", "d", "e", "f"]
    assert board.remaining(3) == []


class Script:
    def __init__(self):
        self.next = InputState()

    def poll(self):
        state, self.next = self.next, InputState()
        return state


def test_restart_gives_a_fresh_game(root, display):
    script = Script()
    game = Game(GameConfig(), root / "levels" / "station", input_source=script, clock=FakeClock())
    first = game.sim
    script.next = InputState(restart=True)
    game.step()
    assert game.sim is first                              # R does nothing while playing
    script.next = InputState(flashlight=True)
    game.step()
    assert first.gameplay.light.on
    first.bus.publish(GameLost("x"))
    game.step()
    script.next = InputState(restart=True)
    game.step()
    assert game.sim is not first
    assert game.sim.gameplay.objectives.state == "playing"
    assert not game.sim.gameplay.light.on
    game.step()                                           # and it draws
