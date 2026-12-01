"""Entity ids and per-type component stores with cached queries."""
from __future__ import annotations

from typing import Any, Callable, TypeVar

T = TypeVar("T")
Listener = Callable[[int, Any], None]


class Registry:
    def __init__(self) -> None:
        self._next = 1
        self._alive: set[int] = set()
        self._stores: dict[type, dict[int, Any]] = {}
        self._versions: dict[type, int] = {}
        self._cache: dict[tuple[type, ...], tuple[tuple[int, ...], list[tuple]]] = {}
        self._added: dict[type, list[Listener]] = {}
        self._removed: dict[type, list[Listener]] = {}

    # ---- entities
    def create(self, *components: Any) -> int:
        entity = self._next
        self._next += 1                      # ids are never reused
        self._alive.add(entity)
        for component in components:
            self.add(entity, component)
        return entity

    def alive(self, entity: int) -> bool:
        return entity in self._alive

    def destroy(self, entity: int) -> None:
        if entity not in self._alive:
            return
        for ctype, store in self._stores.items():
            if entity in store:
                self._drop(entity, ctype, store)
        self._alive.discard(entity)

    # ---- components
    def add(self, entity: int, component: T) -> T:
        if entity not in self._alive:
            raise KeyError(f"entity {entity} does not exist")
        ctype = type(component)
        store = self._stores.setdefault(ctype, {})
        if entity in store:
            self._drop(entity, ctype, store)
        store[entity] = component
        self._versions[ctype] = self._versions.get(ctype, 0) + 1
        for listener in self._added.get(ctype, ()):
            listener(entity, component)
        return component

    def get(self, entity: int, ctype: type[T]) -> T:
        return self._stores[ctype][entity]

    def try_get(self, entity: int, ctype: type[T]) -> T | None:
        store = self._stores.get(ctype)
        return store.get(entity) if store else None

    def has(self, entity: int, ctype: type) -> bool:
        store = self._stores.get(ctype)
        return bool(store) and entity in store

    def remove(self, entity: int, ctype: type) -> None:
        store = self._stores.get(ctype)
        if store and entity in store:
            self._drop(entity, ctype, store)

    def _drop(self, entity: int, ctype: type, store: dict[int, Any]) -> None:
        component = store.pop(entity)
        self._versions[ctype] = self._versions.get(ctype, 0) + 1
        for listener in self._removed.get(ctype, ()):
            listener(entity, component)

    def on_change(self, ctype: type, added: Listener | None = None,
                  removed: Listener | None = None) -> None:
        if added:
            self._added.setdefault(ctype, []).append(added)
        if removed:
            self._removed.setdefault(ctype, []).append(removed)

    # ---- queries
    def query(self, *types: type) -> list[tuple]:
        """[(entity, c1, c2, ...)] for entities holding every type, in ascending entity order.

        The list is cached until a component of one of the types is added or removed, so
        calling this every frame costs a dict lookup. Treat the result as read-only.
        """
        versions = tuple(self._versions.get(t, 0) for t in types)
        hit = self._cache.get(types)
        if hit is not None and hit[0] == versions:
            return hit[1]
        stores = [self._stores.get(t) or {} for t in types]
        smallest = min(stores, key=len)
        rows = [(e, *(s[e] for s in stores))
                for e in sorted(smallest) if all(e in s for s in stores)]
        self._cache[types] = (versions, rows)
        return rows

    def count(self, ctype: type) -> int:
        return len(self._stores.get(ctype, ()))
