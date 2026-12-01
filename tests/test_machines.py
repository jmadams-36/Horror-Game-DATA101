import pytest

from facility.events import NoiseMade, Notice, TaskCompleted
from helpers import collect, face, place, run, tap


class FixedZone:
    def uniform(self, a, b):
        return 0.4


@pytest.fixture
def sim(station):
    station.gameplay.machines.rng = FixedZone()
    place(station, 4.8, 8.5)
    face(station, 3.5, 8.5)
    return station


def press_in_zone(sim):
    machines = sim.gameplay.machines
    for _ in range(2000):
        a = machines.attempt
        if a.zone_start + 0.03 <= a.marker <= a.zone_start + 0.17:
            tap(sim, interact=True)
            return
        tap(sim)
    raise AssertionError("marker never reached the zone")


def test_prompt_and_start(sim):
    assert sim.interaction.prompt() == "[E] fix machine"
    tap(sim, interact=True)
    a = sim.gameplay.machines.attempt
    assert a is not None and a.hits == 0 and a.zone_start == 0.4 and a.marker < 0.05
    assert sim.interaction.prompt() == "[E] press"


def test_three_hits_fix_it(sim):
    noise = collect(sim, NoiseMade)
    tap(sim, interact=True)
    for expected in (1, 2):
        press_in_zone(sim)
        assert sim.gameplay.machines.attempt.hits == expected
    press_in_zone(sim)
    assert "machine:m1" in sim.gameplay.board.done
    assert sim.gameplay.machines.attempt is None and noise == []
    assert sim.interaction.prompt() == "Machine running"


def test_miss_makes_noise_and_allows_retry(sim):
    noise, notices = collect(sim, NoiseMade), collect(sim, Notice)
    tap(sim, interact=True)
    press_in_zone(sim)
    run(sim, 0.45)                                   # marker is now well outside the zone
    tap(sim, interact=True)
    assert noise == [NoiseMade(3.5, 8.5)]
    assert [n.text for n in notices] == ["The machine shrieks."]
    assert sim.gameplay.machines.attempt is None
    assert "machine:m1" not in sim.gameplay.board.done
    tap(sim, interact=True)
    assert sim.gameplay.machines.attempt.hits == 0


def test_marker_bounces(sim):
    tap(sim, interact=True)
    run(sim, 1.5 * sim.config.gameplay.machine_sweep_seconds)
    a = sim.gameplay.machines.attempt
    assert abs(a.marker - 0.5) < 0.04 and a.direction == -1


def test_walking_away_cancels_quietly(sim):
    noise, done = collect(sim, NoiseMade), collect(sim, TaskCompleted)
    tap(sim, interact=True)
    place(sim, 8.5, 9.0)
    tap(sim)
    assert sim.gameplay.machines.attempt is None and noise == [] and done == []


def test_fixed_machine_does_nothing(sim):
    sim.gameplay.board.complete("machine:m1")
    tap(sim, interact=True)
    assert sim.gameplay.machines.attempt is None


def test_checklist_counts_once(station):
    done = collect(station, TaskCompleted)
    place(station, 33.0, 4.8)
    face(station, 33.0, 3.5)
    assert station.interaction.prompt() == "[E] check inventory"
    tap(station, interact=True)
    tap(station, interact=True)
    assert done == [TaskCompleted("inventory")]
    assert station.interaction.prompt() == "Inventory checked"
