"""Edit a level as one text grid, store it as chunks.

    python tools/level_tool.py join  levels/facility  grid.txt    # chunks -> one grid
    python tools/level_tool.py split grid.txt  levels/facility    # grid -> chunks (+ size in level.json)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path


def split(grid_path: Path, level_dir: Path, chunk_size: int | None = None) -> tuple[int, int]:
    rows = [r for r in Path(grid_path).read_text(encoding="utf-8").splitlines() if r]
    width = len(rows[0])
    for y, row in enumerate(rows):
        if len(row) != width:
            raise SystemExit(f"row {y} has length {len(row)}, expected {width}")
    level_dir = Path(level_dir)
    meta_path = level_dir / "level.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    cs = chunk_size or meta.get("chunk_size", 32)
    chunks = level_dir / "chunks"
    chunks.mkdir(parents=True, exist_ok=True)
    for old in chunks.glob("*.json"):
        old.unlink()
    for cy in range(-(-len(rows) // cs)):
        for cx in range(-(-width // cs)):
            part = [r[cx * cs:(cx + 1) * cs] for r in rows[cy * cs:(cy + 1) * cs]]
            (chunks / f"{cx}_{cy}.json").write_text(
                json.dumps({"rows": part}, indent=1) + "\n", encoding="utf-8")
    if meta:
        meta["size"] = [width, len(rows)]
        meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return width, len(rows)


def join(level_dir: Path, grid_path: Path) -> None:
    level_dir = Path(level_dir)
    meta = json.loads((level_dir / "level.json").read_text(encoding="utf-8"))
    width, height = meta["size"]
    cs = meta.get("chunk_size", 32)
    rows = [""] * height
    for cy in range(-(-height // cs)):
        for cx in range(-(-width // cs)):
            part = json.loads((level_dir / "chunks" / f"{cx}_{cy}.json").read_text(encoding="utf-8"))["rows"]
            for y, row in enumerate(part):
                rows[cy * cs + y] += row
    Path(grid_path).write_text("\n".join(rows) + "\n", encoding="utf-8")


def main(argv: list[str]) -> None:
    if len(argv) == 4 and argv[1] == "split":
        w, h = split(Path(argv[2]), Path(argv[3]))
        print(f"wrote {w}x{h} level to {argv[3]}")
    elif len(argv) == 4 and argv[1] == "join":
        join(Path(argv[2]), Path(argv[3]))
        print(f"wrote {argv[3]}")
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv)
