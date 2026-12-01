from dataclasses import dataclass

import pytest

from facility.ecs import Registry


@dataclass
class A:
    v: int = 0


@dataclass
class B:
    v: int = 0


def test_create_get_remove_destroy():
    r = Registry()
    e = r.create(A(1))
    assert r.get(e, A).v == 1 and r.has(e, A) and not r.has(e, B)
    assert r.try_get(e, B) is None
    r.remove(e, A)
    assert not r.has(e, A)
    with pytest.raises(KeyError):
        r.get(e, A)
    r.destroy(e)
    assert not r.alive(e)
    with pytest.raises(KeyError):
        r.add(e, A())


def test_query_needs_all_types_and_is_ordered():
    r = Registry()
    e1 = r.create(A(1), B(1))
    r.create(A(2))
    e3 = r.create(B(3), A(3))
    assert [row[0] for row in r.query(A, B)] == [e1, e3]
    assert r.query(A, B)[1][1].v == 3


def test_query_cache_follows_changes():
    r = Registry()
    e1 = r.create(A(1))
    first = r.query(A, B)
    assert first == [] and r.query(A, B) is first      # cached
    r.add(e1, B(1))
    assert [row[0] for row in r.query(A, B)] == [e1]
    r.destroy(e1)
    assert r.query(A, B) == []


def test_ids_are_not_reused():
    r = Registry()
    e1 = r.create()
    r.destroy(e1)
    assert r.create() != e1


def test_listeners_fire_on_add_remove_and_destroy():
    r = Registry()
    log = []
    r.on_change(A, added=lambda e, c: log.append(("+", e, c.v)),
                removed=lambda e, c: log.append(("-", e, c.v)))
    e = r.create(A(5))
    r.destroy(e)
    assert log == [("+", e, 5), ("-", e, 5)]
