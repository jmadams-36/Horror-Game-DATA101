"""Turns device input into game actions. Systems only ever see an InputState."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import pygame


@dataclass(slots=True)
class InputState:
    forward: bool = False
    back: bool = False
    strafe_left: bool = False
    strafe_right: bool = False
    turn_left: bool = False
    turn_right: bool = False
    sprint: bool = False
    mouse_dx: float = 0.0
    interact: bool = False        # pressed this frame
    toggle_map: bool = False      # pressed this frame
    flashlight: bool = False      # pressed this frame
    restart: bool = False         # pressed this frame
    clipboard: bool = False       # held
    fire: bool = False            # left mouse button pressed this frame
    click: tuple[int, int] | None = None   # where it was pressed
    choice: int | None = None     # number key 1-5 pressed this frame, as 0-4
    quit: bool = False


class InputSource(Protocol):
    def poll(self) -> InputState: ...


_CHOICE_KEYS = (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5)


def state_from_pygame(events, keys, mouse_dx) -> InputState:
    state = InputState(
        forward=bool(keys[pygame.K_w] or keys[pygame.K_UP]),
        back=bool(keys[pygame.K_s] or keys[pygame.K_DOWN]),
        strafe_left=bool(keys[pygame.K_a]),
        strafe_right=bool(keys[pygame.K_d]),
        turn_left=bool(keys[pygame.K_LEFT]),
        turn_right=bool(keys[pygame.K_RIGHT]),
        sprint=bool(keys[pygame.K_LSHIFT]),
        clipboard=bool(keys[pygame.K_q]),
        mouse_dx=mouse_dx,
    )
    for e in events:
        if e.type == pygame.QUIT:
            state.quit = True
        elif e.type == pygame.KEYDOWN:
            if e.key == pygame.K_ESCAPE:
                state.quit = True
            elif e.key == pygame.K_TAB:
                state.toggle_map = not state.toggle_map
            elif e.key == pygame.K_e:
                state.interact = True
            elif e.key == pygame.K_f:
                state.flashlight = True
            elif e.key == pygame.K_r:
                state.restart = True
            elif e.key in _CHOICE_KEYS:
                state.choice = _CHOICE_KEYS.index(e.key)
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            state.fire = True
            state.click = tuple(e.pos)
    return state


class PygameInput:
    """Keyboard and captured mouse."""

    def __init__(self) -> None:
        self._captured = None
        self.set_captured(True)

    def set_captured(self, captured: bool) -> None:
        """Captured: hidden cursor that turns the view. Released: a pointer for clicking."""
        if captured == self._captured:
            return
        self._captured = captured
        pygame.event.set_grab(captured)
        pygame.mouse.set_visible(not captured)
        pygame.mouse.get_rel()            # discard the jump from grabbing the mouse

    def poll(self) -> InputState:
        events = pygame.event.get()
        mouse_dx, _ = pygame.mouse.get_rel()
        return state_from_pygame(events, pygame.key.get_pressed(), mouse_dx)
