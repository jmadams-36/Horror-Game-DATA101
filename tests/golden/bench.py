"""Compare frame time of the original and the restructured game on the same scripted run.

    python tests/golden/bench.py
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from golden import capture_new, capture_original  # noqa: E402
from golden.scripted import demo_script  # noqa: E402


def main(rounds=3):
    script = demo_script()
    best = {"original": 1e9, "new": 1e9}
    for _ in range(rounds):
        for name, mod in (("original", capture_original), ("new", capture_new)):
            t = {}
            mod.run(script, timing=t)
            best[name] = min(best[name], t["seconds"] / len(script) * 1000)
    print(f"original {best['original']:.2f} ms/frame   new {best['new']:.2f} ms/frame   "
          f"({best['new'] / best['original'] * 100 - 100:+.1f}%)")
    return best


if __name__ == "__main__":
    main()
