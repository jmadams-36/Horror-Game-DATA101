"""Builds the game from its parts and runs the frame loop. No game rules live here."""
from __future__ import annotations

import random
from pathlib import Path
from typing import Callable

import pygame

from .audio import AudioService, NullAudio
from .config import GameConfig
from .ecs.components import Eye, Facing, Position
from .input import InputSource, PygameInput
from .render.actors import ActorArt
from .render.backdrop import Backdrop
from .render.camera import Camera
from .render.lighting import DistanceFog, Flashlight
from .render.raycaster import Raycaster
from .render.sprites import SpriteRenderer
from .render.textures import TextureLibrary, make_orb
from .simulation import Simulation
from .ui.hud import Hud
from .ui.clipboard import Clipboard
from .ui.machine_bar import MachineBar
from .ui.minimap import Minimap
from .ui.textbox import TextBox
from .world.loader import load_level


class Game:
    def __init__(self, config: GameConfig, level_dir: str | Path,
                 input_source: InputSource | None = None, clock=None,
                 audio: AudioService | None = None,
                 on_frame: Callable[[pygame.Surface], None] | None = None,
                 texture_seed: int = 7) -> None:
        self.config = config
        display, render = config.display, config.render
        pygame.init()
        self.screen = pygame.display.set_mode((display.width, display.height))
        pygame.display.set_caption(display.title)
        self._clock = clock or pygame.time.Clock()
        self._input = input_source or PygameInput()
        self._on_frame = on_frame
        self.audio = audio or NullAudio()

        self._level_dir = level_dir
        self._texture_seed = texture_seed
        self.lighting_override: tuple[bool, bool] | None = None   # (on, ambient), for tests
        self._build()

    def _build(self) -> None:
        """Everything that depends on the level and the simulation; run again on restart."""
        config = self.config
        display, render = config.display, config.render
        level = load_level(self._level_dir)
        rng = random.Random(self._texture_seed)
        if level.lighting == "dark":
            self.lighting = Flashlight(render.shade_levels, config.gameplay, display.plane_len,
                                       display.num_rays)
        else:
            self.lighting = DistanceFog(render.shade_levels, render.max_dist)
        textures = TextureLibrary(level.theme, render, self.lighting, rng)
        backdrop = Backdrop(display, config.world, render, self.lighting, level.theme)
        pickup_sprites = [make_orb(color) for color in level.pickup_colors]

        art = ActorArt(random.Random(self._texture_seed + 1))
        self.sim = sim = Simulation(config, level, pickup_sprites, rng, sprite_for=art.sprite_for)
        self._backdrop = backdrop
        self._raycaster = Raycaster(display, config.world, render, self.lighting, textures,
                                    backdrop, sim.window)
        self._sprites = SpriteRenderer(display, self.lighting, sim.registry, sim.spatial, sim.window)
        self._minimap = Minimap(level, sim.window, sim.registry, sim.spatial, sim.bus)
        self._hud = Hud(display, sim.progress, sim.interaction, sim.gameplay)
        self._zbuf = self._raycaster.new_depth_buffer()
        self.textbox = TextBox(display)
        self._clipboard = Clipboard(display)
        self._machine_bar = MachineBar(display, config.gameplay)
        self._portrait_for = art.portrait_for
        self._choosing = False
        self.show_map = sim.gameplay is None      # the map would give the monster away

    def restart(self) -> None:
        self._build()

    def camera(self) -> Camera:
        registry, player = self.sim.registry, self.sim.player
        pos = registry.get(player, Position)
        return Camera.looking(pos.x, pos.y, registry.get(player, Eye).height,
                              registry.get(player, Facing).angle, self.config.display.plane_len)

    def step(self) -> bool:
        """Advance and draw one frame. Returns False when the player asked to quit."""
        dt = min(self._clock.tick(self.config.display.fps) / 1000.0, self.config.max_dt)
        state = self._input.poll()
        if state.quit:
            return False
        gameplay = self.sim.gameplay
        if state.toggle_map and gameplay is None:
            self.show_map = not self.show_map
        if state.restart and gameplay is not None and gameplay.objectives.state != "playing":
            self.restart()
        if gameplay is not None:
            self._route_pointer(state, gameplay)
        self.sim.step(dt, state)

        self._sync_lighting()
        screen, camera = self.screen, self.camera()
        self._backdrop.draw(screen, camera.angle)
        self._raycaster.render(screen, camera, self._zbuf)
        self._sprites.render(screen, camera, self._zbuf, self.sim.time)
        if self.show_map:
            self._minimap.draw(screen, camera)
        self._hud.draw(screen, self._clock.get_fps())
        if self.sim.gameplay is not None:
            game = self.sim.gameplay
            if game.objectives.state == "playing":
                self._machine_bar.draw(screen, game.machines.attempt)
            if state.clipboard and game.objectives.state == "playing":
                self._clipboard.draw(screen, game.board, game.npcs)
            self.textbox.draw(screen, game.dialogue, self._portrait_for)
        pygame.display.flip()
        if self._on_frame:
            self._on_frame(screen)
        return True

    def _route_pointer(self, state, gameplay) -> None:
        """While a text box offers options the mouse is a pointer: it picks an option
        instead of turning the view or firing."""
        box = gameplay.dialogue.current
        choosing = (box is not None and bool(box.options)
                    and gameplay.objectives.state == "playing")
        if choosing != self._choosing:
            self._choosing = choosing
            set_captured = getattr(self._input, "set_captured", None)
            if set_captured is not None:
                set_captured(not choosing)
        if choosing:
            if state.click is not None and state.choice is None:
                state.choice = self.textbox.option_at(state.click, box)
            state.mouse_dx = 0.0
            state.fire = False

    def _sync_lighting(self) -> None:
        if not isinstance(self.lighting, Flashlight):
            return
        gameplay = self.sim.gameplay
        if self.lighting_override is not None:
            self.lighting.on, self.lighting.ambient = self.lighting_override
        elif gameplay is not None:
            self.lighting.on, self.lighting.ambient = gameplay.light.on, gameplay.light.ambient

    def run(self) -> None:
        while self.step():
            pass
