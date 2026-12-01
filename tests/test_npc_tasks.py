from facility.ecs.components import Interactable, Position, Sprite
from facility.ecs.slots import Npc
from facility.events import NpcSent
from helpers import collect, npc_named, run, talk_to, tap


def record_returns(sim):
    returns = []
    sim.gameplay.npcs.on_return = lambda npc, task: returns.append((npc, task))
    return returns


def test_three_npcs_in_the_office(station):
    rows = station.registry.query(Npc, Position, Interactable)
    assert [n.name for _, n, _, _ in rows] == ["Mara", "Tobin", "Elise"]
    assert all(station.gameplay.placements.in_office(p.x, p.y) for _, _, p, _ in rows)
    assert all(station.gameplay.npcs.status(e) == "idle" for e, *_ in rows)
    mara = npc_named(station, "Mara")
    assert station.gameplay.board.remaining(mara)[0] == "Reset breaker C"


def test_talk_offers_the_next_task(station):
    talk_to(station, "Mara")
    box = station.gameplay.dialogue.current
    assert box.speaker == "Mara" and box.options == ["Go do: Reset breaker C", "Never mind"]
    tap(station, choice=1)
    assert station.gameplay.dialogue.current is None
    assert station.gameplay.npcs.status(npc_named(station, "Mara")) == "idle"


def test_send_makes_them_leave_and_vanish(station):
    record_returns(station)
    sent = collect(station, NpcSent)
    mara = npc_named(station, "Mara")
    talk_to(station, "Mara")
    tap(station, choice=0)
    assert station.gameplay.dialogue.current is None
    assert station.gameplay.npcs.status(mara) == "leaving"
    assert sent == [NpcSent(mara, "Reset breaker C")]
    run(station, 0.5)
    assert station.registry.get(mara, Position).x > 3.0          # walking to the door
    run(station, 6.5)
    assert not station.registry.has(mara, Position) and not station.registry.has(mara, Sprite)
    assert station.gameplay.npcs.status(mara) == "away"
    assert station.gameplay.board.away[mara] == "Reset breaker C"


def test_trip_takes_45_seconds(station):
    returns = record_returns(station)
    mara = npc_named(station, "Mara")
    station.gameplay.npcs.send(mara)
    run(station, 44.9)
    assert returns == []
    run(station, 0.2)
    assert returns == [(mara, "Reset breaker C")]
    assert station.gameplay.npcs.status(mara) == "waiting"
    run(station, 50)
    assert len(returns) == 1


def test_one_trip_at_a_time_per_npc(station):
    record_returns(station)
    sent = collect(station, NpcSent)
    mara = npc_named(station, "Mara")
    station.gameplay.npcs.send(mara)
    station.gameplay.npcs.send(mara)
    assert len(sent) == 1


def test_all_three_can_be_away(station):
    returns = record_returns(station)
    for name in ("Mara", "Tobin", "Elise"):
        station.gameplay.npcs.send(npc_named(station, name))
    run(station, 46)
    assert len(returns) == 3 and len(station.gameplay.board.away) == 3


def test_come_home_and_send_back_out(station):
    returns = record_returns(station)
    mara = npc_named(station, "Mara")
    station.gameplay.npcs.send(mara)
    run(station, 46)
    station.gameplay.npcs.send_back_out(mara)
    assert station.gameplay.npcs.status(mara) == "away"
    run(station, 46)
    assert returns == [(mara, "Reset breaker C")] * 2
    station.gameplay.npcs.come_home(mara)
    pos = station.registry.get(mara, Position)
    assert (pos.x, pos.y) == (3.0, 21.5) and station.gameplay.npcs.status(mara) == "idle"
    assert mara not in station.gameplay.board.away


def test_done_npc_has_nothing_to_offer(station):
    mara = npc_named(station, "Mara")
    for task in list(station.gameplay.board.remaining(mara)):
        station.gameplay.board.complete(task)
    talk_to(station, "Mara")
    assert station.gameplay.dialogue.current.options == ["OK"]
    tap(station, choice=0)
    assert station.gameplay.dialogue.current is None
