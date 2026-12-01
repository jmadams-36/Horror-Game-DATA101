from facility.audio import NullAudio
from facility.ecs import Registry
from facility.ecs.components import Interactable, Position
from facility.ecs.slots import (AlwaysActive, Dialogue, Disguise, Health, Npc, TaskAssignment,
                                Weapon)


def test_slots_attach_and_query():
    r = Registry()
    npc = r.create(Position(3.5, 4.5), Npc("Avery"), Interactable("talk"), AlwaysActive(),
                   TaskAssignment("restore_power", (27, 8)), Dialogue({"default": ["Hello."]}))
    player = r.create(Position(1.5, 1.5), Weapon("handgun", 6), Health(3, 3))
    assert [e for e, *_ in r.query(Npc, TaskAssignment)] == [npc]
    assert r.get(player, Weapon).ammo == 6 and r.get(player, Health).alive
    assert r.get(npc, TaskAssignment).status == "idle"


def test_dialogue_falls_back_to_default():
    d = Dialogue({"default": ["Hi."], "returned": ["It's done.", "Can we talk alone?"]})
    assert d.lines_for("returned") == ["It's done.", "Can we talk alone?"]
    assert d.lines_for("unknown") == ["Hi."]
    assert Dialogue().lines_for("anything") == []


def test_an_entity_that_gains_a_disguise_shows_up_in_the_query():
    r = Registry()
    real = r.create(Npc("Avery"))
    impostor = r.create(Npc("Avery"))
    assert r.query(Npc, Disguise) == []
    r.add(impostor, Disguise(appears_as=real, tells=["no_blink", "repeats_last_word"]))
    assert [e for e, *_ in r.query(Npc, Disguise)] == [impostor]


def test_null_audio_accepts_calls():
    assert NullAudio().play("door_open", 3.0, 4.0) is None
