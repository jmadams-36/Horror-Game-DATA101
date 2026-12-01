"""Facility Raycaster 2.5D: the horror game.

Run:    pip install pygame-ce      (or pygame)
        python main.py

Controls:
    W/S or Up/Down   move forward/back
    A/D              strafe
    Left/Right/mouse turn
    Shift            sprint
    E                interact (talk, doors, machines, answer a knock)
    F                flashlight
    Q (hold)         clipboard
    1-5 / click      pick a text-box option
    Left click       fire (during an attack)
    R                restart after the game ends
    Esc              quit

The rules are in README.md.
"""
import sys
from pathlib import Path

import pygame

from facility.config import GameConfig
from facility.game import Game
from facility.world.loader import LevelError


def main() -> None:
    try:
        game = Game(GameConfig(), Path(__file__).resolve().parent / "levels" / "station")
    except LevelError as err:
        pygame.quit()
        sys.exit(f"Could not load the level: {err}")
    game.run()
    pygame.quit()


if __name__ == "__main__":
    main()
