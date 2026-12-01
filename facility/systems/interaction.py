from __future__ import annotations

import math
from typing import Protocol

from ..ecs import Registry, SpatialGrid
from ..ecs.components import Facing, Interactable, Position


class InteractionHandler(Protocol):
    def prompt(self, actor: int, target: int) -> str:
        """Text shown while `target` is the thing the actor would interact with."""

    def interact(self, actor: int, target: int, in_reach: list[int]) -> None:
        """`in_reach` holds every interactable of the same kind the actor is facing,
        nearest first (it starts with `target`)."""


class InteractionSystem:
    """Finds what the actor is looking at and hands it to the handler for its kind.
    Doors are one kind; a talking NPC or a key on a table is just another handler."""

    CLOSE = 0.6            # this near, facing does not matter
    FACING_DOT = 0.35      # otherwise the target must be roughly ahead

    def __init__(self, registry: Registry, spatial: SpatialGrid, actor: int,
                 max_reach: float = 3.0) -> None:
        self._registry = registry
        self._spatial = spatial
        self._actor = actor
        self._max_reach = max_reach
        self._handlers: dict[str, InteractionHandler] = {}

    def register(self, kind: str, handler: InteractionHandler) -> None:
        self._handlers[kind] = handler

    def in_front(self) -> list[tuple[int, Interactable]]:
        """Interactables the actor is close to and roughly facing, nearest first."""
        registry = self._registry
        pos = registry.get(self._actor, Position)
        angle = registry.get(self._actor, Facing).angle
        dx, dy = math.cos(angle), math.sin(angle)
        found = []
        for e in self._spatial.in_radius(pos.x, pos.y, self._max_reach):
            item = registry.try_get(e, Interactable)
            if item is None or e == self._actor:
                continue
            other = registry.get(e, Position)
            vx, vy = other.x - pos.x, other.y - pos.y
            d = math.hypot(vx, vy)
            if d < item.reach and (d < self.CLOSE or (vx * dx + vy * dy) / d > self.FACING_DOT):
                found.append((d, other.y, other.x, e, item))
        found.sort(key=lambda f: f[:4])
        return [(e, item) for _, _, _, e, item in found]

    def trigger(self) -> None:
        found = self.in_front()
        if not found:
            return
        target, item = found[0]
        handler = self._handlers.get(item.kind)
        if handler is not None:
            same_kind = [e for e, other in found if other.kind == item.kind]
            handler.interact(self._actor, target, same_kind)

    def prompt(self) -> str | None:
        found = self.in_front()
        if not found:
            return None
        target, item = found[0]
        handler = self._handlers.get(item.kind)
        return handler.prompt(self._actor, target) if handler else None
