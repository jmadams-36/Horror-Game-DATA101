from conftest import make_station
from facility.config import GameConfig
from facility.game import Game
from facility.input import InputState
from facility.ui.clipboard import Clipboard
from golden.scripted import FakeClock
from helpers import face, npc_named, place, run, send, tap, wait_for_knock


def fix_machine(sim, spot):
    place(sim, spot.x, spot.y + 1.2) if spot.id == "m5" else place(sim, spot.x + 1.3, spot.y)
    if spot.x > 32 and spot.id != "m5":
        place(sim, spot.x - 1.3, spot.y)
    face(sim, spot.x, spot.y)
    machines = sim.gameplay.machines
    while not machines.fixed(next(e for e, t in machines._task.items() if t == f"machine:{spot.id}")):
        tap(sim, interact=True)                          # start (or retry after a miss)
        for _ in range(3):
            for _ in range(600):
                a = machines.attempt
                if a is None or a.zone_start + 0.03 <= a.marker <= a.zone_start + 0.17:
                    break
                tap(sim)
            if machines.attempt is None:
                break
            tap(sim, interact=True)


def test_win_run(root):
    sim = make_station(root, {"replace_base": 0.0, "replace_per_task": 0.0})
    game, p = sim.gameplay, sim.gameplay.placements
    spots = list(p.machines)
    while game.board.npc_tasks_left:
        place(sim, 5.0, 22.5)
        for npc in game.npcs.ids:
            game.npcs.send(npc)
        run(sim, 8.0)                                    # they walk out; the door shuts
        if spots:
            fix_machine(sim, spots.pop())                # do your own work while they are out
        place(sim, 5.0, 22.5)
        while game.board.away:
            if game.door.at_door is not None:
                game.door.let_in()
            run(sim, 0.5)
    assert spots == [] and not game.light.on
    place(sim, p.checklist[0], p.checklist[1] + 1.2)
    face(sim, *p.checklist)
    tap(sim, interact=True)
    assert game.board.left == 0
    game.monster.teleport(9.0, 39.0)
    place(sim, 55.5, 24.5, angle=0.0)
    tap(sim, interact=True)
    run(sim, 3.0, forward=True)
    assert game.objectives.state == "won"


def test_lose_by_letting_it_in(root):
    sim = make_station(root, {"replace_base": 1.0, "replace_cap": 1.0})
    send(sim, "Mara")
    assert wait_for_knock(sim).imposter
    sim.gameplay.door.let_in()
    run(sim, 5.2)
    assert sim.gameplay.objectives.state == "lost"
    assert sim.gameplay.objectives.reason == "It was never one of yours."


def test_lose_in_the_hallway(root):
    sim = make_station(root)
    place(sim, 25.5, 8.5)
    sim.gameplay.monster.teleport(18.5, 8.5)
    tap(sim, flashlight=True)
    run(sim, 3.0)
    assert sim.gameplay.objectives.state == "lost"
    assert sim.gameplay.objectives.reason == "It caught you in the dark."


def test_clipboard_lists_who_is_out_and_what_is_left(root, display):
    sim = make_station(root)
    mara = send(sim, "Mara")
    sim.gameplay.board.complete("machine:m2")
    rows = [text for text, _ in Clipboard(GameConfig().display).lines(sim.gameplay.board,
                                                                      sim.gameplay.npcs)]
    assert rows[0] == "CLIPBOARD   1/21 done"
    assert "Mara - out: Reset breaker C" in rows and "Tobin - in the office" in rows
    assert "   [ ] Fix machine m1" in rows and "   [ ] Fix machine m2" not in rows
    assert "   [ ] Inventory check" in rows
    sim.gameplay.npcs.kill(mara)
    rows = [text for text, _ in Clipboard(GameConfig().display).lines(sim.gameplay.board,
                                                                      sim.gameplay.npcs)]
    assert "Mara - gone" in rows


class Still:
    def poll(self):
        return InputState(clipboard=True)


def test_both_levels_draw_every_screen(root, display):
    old = Game(GameConfig(), root / "levels" / "facility", input_source=Still(), clock=FakeClock())
    for _ in range(30):
        assert old.step()
    assert old.sim.gameplay is None and old.sim.progress.total > 0

    game = Game(GameConfig(), root / "levels" / "station", input_source=Still(), clock=FakeClock())
    g = game.sim.gameplay
    game.step()                                          # office, clipboard held
    send(game.sim, "Mara")
    g.machines.attempt = None
    from facility.systems.door_encounter import Visitor
    g.attack.begin(Visitor(g.npcs.ids[0], "Mara", "x", imposter=True))
    game.step()                                          # attack HUD, creature, spots
    from facility.events import GameLost
    game.sim.bus.publish(GameLost("x"))
    game.step()                                          # lose screen
