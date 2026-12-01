"""Components in use today. Plain data only: behaviour lives in systems."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class Position:
    x: float
    y: float
    z: float = 0.0            # height of the floor the entity stands on


@dataclass(slots=True)
class Facing:
    angle: float              # radians, 0 = +x (east), increasing clockwise on the map


@dataclass(slots=True)
class Body:
    radius: float             # collision circle


@dataclass(slots=True)
class Eye:
    height: float             # absolute camera height, eased toward floor + eye_h


@dataclass(slots=True)
class MoveIntent:
    dx: float = 0.0           # desired displacement this frame, before collision
    dy: float = 0.0


@dataclass(slots=True)
class PlayerControl:
    """Marks the entity driven by the input device."""


@dataclass(slots=True)
class Sprite:
    surface: Any              # a pygame Surface with per-pixel alpha
    scale: float = 0.4        # size in wall units
    z_offset: float = 0.24    # centre height above the entity's floor


@dataclass(slots=True)
class Hover:
    phase: float
    amplitude: float = 0.04
    speed: float = 2.5


@dataclass(slots=True)
class Pickup:
    reach: float = 0.5
    z_tolerance: float = 0.3


@dataclass(slots=True)
class Door:
    tx: int                   # tile the door occupies
    ty: int
    open: float = 0.0         # 0 shut .. 1 fully open
    target: int = 0           # 0 closing/closed, 1 opening/open


@dataclass(slots=True)
class Interactable:
    kind: str                 # selects the handler registered with the InteractionSystem
    reach: float = 1.8


@dataclass(slots=True)
class BeamOnly:
    """The sprite is drawn only where the flashlight beam falls on it."""


@dataclass(slots=True)
class Locked:
    """On a door: it cannot be opened. `reason` is shown as the prompt."""
    reason: str = "Locked"
