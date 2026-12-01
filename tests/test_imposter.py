import random

from facility.config import GameplayConfig
from facility.systems import imposter
from facility.systems.door_encounter import Visitor

CFG = GameplayConfig()
TASKS = [f"Task {c}" for c in "ABCDEFGHIJKLMNO"]


def test_chance_table():
    chance = lambda done: round(imposter.replacement_chance(done, CFG), 6)
    assert [chance(n) for n in (0, 3, 8, 15)] == [0.10, 0.25, 0.50, 0.50]


def test_one_or_two_tells():
    rng = random.Random(3)
    picks = [imposter.pick_tells(rng) for _ in range(1000)]
    assert {len(p) for p in picks} == {1, 2}
    assert set().union(*picks) == {"name", "task", "repeat"}


def test_misspell():
    for name in ("Mara", "Tobin", "Elise"):
        for seed in range(200):
            wrong = imposter.misspell(name, random.Random(seed))
            assert wrong != name and wrong[0] == name[0]
            assert abs(len(wrong) - len(name)) <= 1
            assert sorted(set(wrong.lower())) == sorted(set(name.lower()))


def test_wrong_task_is_wrong():
    for seed in range(100):
        wrong = imposter.wrong_task("Task C", TASKS, random.Random(seed))
        assert wrong in TASKS and wrong != "Task C"


def test_stutter_adds_one_repeated_word():
    for seed in range(50):
        line = "I was on: Reset breaker C."
        out = imposter.stutter(line, random.Random(seed)).split()
        words = line.split()
        assert len(out) == len(words) + 1
        i = next(i for i in range(len(words)) if out[i] != words[i] or i == len(words) - 1
                 or out[i + 1] == out[i])
        assert out[i].strip(".:,").lower() == out[i + 1].strip(".:,").lower()


def visitor(*tells):
    real = Visitor(1, "Mara", "Task C")
    made = imposter.make_imposter(real, TASKS, random.Random(5))
    made.tells = frozenset(tells)
    return made


def test_make_imposter():
    made = visitor("name")
    assert made.imposter and made.frightened and made.name == "Mara" and made.task_id == "Task C"
    assert made.fake_name != "Mara" and made.fake_task != "Task C"
    assert 1 <= len(imposter.make_imposter(Visitor(1, "Mara", "Task C"), TASKS,
                                           random.Random(1)).tells) <= 2


def test_tells_show_only_on_their_question():
    rng = random.Random(2)
    who, task = "It's Mara.", "I was on: Task C."
    v = visitor("name")
    assert imposter.answer(v, "who", "", rng) == f"It's {v.fake_name}." != who
    assert imposter.answer(v, "task", "", rng) == task
    v = visitor("task")
    assert imposter.answer(v, "who", "", rng) == who
    assert imposter.answer(v, "task", "", rng) == f"I was on: {v.fake_task}." != task
    v = visitor("repeat")
    for question, clean in (("who", who), ("task", task), ("again", "Something I said.")):
        said = imposter.answer(v, question, "Something I said.", rng)
        assert len(said.split()) == len(clean.split()) + 1
    v = visitor("name", "task")
    assert imposter.answer(v, "who", "", rng) != who and imposter.answer(v, "task", "", rng) != task


def test_real_answers_are_clean():
    rng = random.Random(2)
    real = Visitor(1, "Mara", "Task C")
    assert imposter.answer(real, "who", "", rng) == "It's Mara."
    assert imposter.answer(real, "task", "", rng) == "I was on: Task C."
    assert imposter.answer(real, "again", "It's Mara.", rng) == "It's Mara."
