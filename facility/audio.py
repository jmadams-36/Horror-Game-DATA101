"""Sound goes through this interface. The default is silent; a real mixer-backed service
can replace it without any caller changing."""
from __future__ import annotations

from typing import Protocol


class AudioService(Protocol):
    def play(self, name: str, x: float | None = None, y: float | None = None) -> None:
        """Play a named sound, optionally positioned in the world."""


class NullAudio:
    def play(self, name: str, x: float | None = None, y: float | None = None) -> None:
        return None
