"""Tile definitions. A level's legend maps one character to one TileDef."""
from __future__ import annotations

from dataclasses import dataclass

KIND_OPEN = 0
KIND_WALL = 1
KIND_DOOR = 2
_KINDS = {"floor": KIND_OPEN, "wall": KIND_WALL, "door": KIND_DOOR}

DEFAULT_WALL_MAP_COLOR = (205, 205, 215, 230)
DEFAULT_OPEN_MAP_COLOR = (70, 72, 84, 190)
FILLER_CHAR = "\0"


class TileError(ValueError):
    pass


@dataclass(frozen=True)
class TileDef:
    char: str
    kind: int
    wall_tex: int = 0        # texture id (walls only)
    floor_id: int = 0        # floor material id; 0 means "already painted by the backdrop"
    height: float = 0.0      # floor height in wall units
    roof: bool = False
    state: int = 0           # equal for tiles that look the same from above and below
    spawnable: bool = True   # may random pickups be placed here?
    map_color: tuple = DEFAULT_OPEN_MAP_COLOR

    @property
    def solid(self) -> bool:
        return self.kind == KIND_WALL


@dataclass(frozen=True)
class Theme:
    """Named materials of a level, resolved to the small integer ids the renderer indexes by."""
    textures: dict          # name -> {"generator": str, "args": dict}, in generation order
    floors: dict            # name -> (r, g, b) or None for backdrop floors
    roles: dict             # "riser" | "door" | "lintel" | "edge" -> texture name
    roof_color: tuple

    @property
    def texture_ids(self) -> dict[str, int]:
        return {name: i for i, name in enumerate(self.textures)}

    @property
    def floor_ids(self) -> dict[str, int]:
        ids, nxt = {}, 1
        for name, color in self.floors.items():
            if color is None:
                ids[name] = 0
            else:
                ids[name] = nxt
                nxt += 1
        return ids

    @property
    def floor_colors(self) -> dict[int, tuple]:
        ids = self.floor_ids
        return {ids[n]: tuple(c) for n, c in self.floors.items() if c is not None}

    def role_id(self, role: str) -> int:
        return self.texture_ids[self.roles[role]]


class TileRegistry:
    """All tile definitions of a level, addressable by character or by compact index.

    Index 0 is always the filler: the solid tile used outside the level.
    """

    def __init__(self, defs: list[TileDef]) -> None:
        self._defs = defs
        self._by_char = {d.char: i for i, d in enumerate(defs)}

    @classmethod
    def from_legend(cls, legend: dict, theme: Theme) -> "TileRegistry":
        tex_ids, floor_ids = theme.texture_ids, theme.floor_ids
        defs = [TileDef(FILLER_CHAR, KIND_WALL, wall_tex=theme.role_id("edge"),
                        map_color=(0, 0, 0, 0))]
        states: dict[tuple, int] = {}
        for char, spec in legend.items():
            if len(char) != 1:
                raise TileError(f"legend key {char!r} must be a single character")
            try:
                kind = _KINDS[spec["kind"]]
                if kind == KIND_WALL:
                    defs.append(TileDef(char, kind, wall_tex=tex_ids[spec["texture"]],
                                        map_color=tuple(spec.get("map_color", DEFAULT_WALL_MAP_COLOR))))
                    continue
                fid = floor_ids[spec["floor"]]
            except KeyError as missing:
                raise TileError(f"legend entry {char!r}: unknown or missing {missing}") from None
            height = float(spec.get("height", 0.0))
            roof = bool(spec.get("roof", False))
            state = states.setdefault((fid, height, roof), len(states))
            defs.append(TileDef(char, kind, floor_id=fid, height=height, roof=roof, state=state,
                                spawnable=bool(spec.get("spawnable", kind == KIND_OPEN)),
                                map_color=tuple(spec.get("map_color", DEFAULT_OPEN_MAP_COLOR))))
        if len(defs) > 255:
            raise TileError("a level can define at most 254 tile types")
        return cls(defs)

    @property
    def filler(self) -> TileDef:
        return self._defs[0]

    def __len__(self) -> int:
        return len(self._defs)

    def by_index(self, index: int) -> TileDef:
        return self._defs[index]

    def by_char(self, char: str) -> TileDef:
        return self._defs[self._by_char[char]]

    def index_of(self, char: str) -> int:
        return self._by_char[char]

    def __contains__(self, char: str) -> bool:
        return char in self._by_char
