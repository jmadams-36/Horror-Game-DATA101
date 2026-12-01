import math

import pygame

from facility.config import GameConfig
from facility.ecs import Registry
from facility.ecs.components import Position
from facility.game import Game
from facility.input import InputState, state_from_pygame
from facility.render.lighting import DistanceFog, Flashlight
from facility.systems.light import LightState, LightSystem
from facility.world.loader import load_level
from facility.world.placements import read_placements
from golden.scripted import FakeClock

CFG = GameConfig()
N = CFG.display.num_rays


def flashlight():
    return Flashlight(CFG.render.shade_levels, CFG.gameplay, CFG.display.plane_len, N)


def test_cone_columns():
    light = flashlight()
    assert set(light.column_bands(N)) == {0}
    light.on = True
    cols = light.column_bands(N)
    limit = math.tan(math.radians(20)) / CFG.display.plane_len
    expected = sum(1 for i in range(N) if abs(2.0 * i / N - 1.0) <= limit)
    assert cols[N // 2] == 1 and cols[0] == 0 and cols[N - 1] == 0
    assert sum(cols) == expected and 0 < expected < N
    light.on, light.ambient = False, True
    assert set(light.column_bands(N)) == {1}


def test_ranges():
    light = flashlight()
    assert light.bands[0].max_dist == 2.0 and light.bands[1].max_dist == 10.0
    assert light.texture_factor(light.shade_levels - 1, 0) == 0.0
    assert light.texture_factor(0, 0) == 1.0


def test_in_beam():
    light = flashlight()
    assert not light.in_beam(N // 2, 5.0)
    light.ambient = True
    assert not light.in_beam(N // 2, 5.0)
    light.on = True
    assert light.in_beam(N // 2, 9.9)
    assert not light.in_beam(N // 2, 10.1)
    assert not light.in_beam(0, 5.0)


def test_fog_has_no_bands():
    fog = DistanceFog(16, 16.0)
    assert fog.bands is None and fog.column_bands(N) is None and fog.in_beam(0, 99.0)


def test_f_key_maps_to_flashlight():
    class Keys:
        def __getitem__(self, k):
            return False
    state = state_from_pygame([pygame.event.Event(pygame.KEYDOWN, key=pygame.K_f)], Keys(), 0)
    assert state.flashlight


def test_f_toggles(root):
    placements = read_placements(load_level(root / "levels" / "station"))
    registry = Registry()
    player = registry.create(Position(5.0, 22.5))
    inputs = [InputState()]
    light = LightState()
    system = LightSystem(registry, player, placements, lambda: inputs[0], light)
    system.update(0.016)
    assert not light.on and light.ambient
    inputs[0] = InputState(flashlight=True)
    system.update(0.016)
    assert light.on
    system.update(0.016)
    assert not light.on
    registry.get(player, Position).x = 9.0
    system.update(0.016)
    assert not light.ambient


class Still:
    def poll(self):
        return InputState()


def test_dark_frame_differs_from_lit(root, display):
    game = Game(GameConfig(), root / "levels" / "station", input_source=Still(), clock=FakeClock())
    frames = {}
    width, half = CFG.display.width, CFG.display.half
    for on in (False, True):
        game.lighting_override = (on, False)
        game.step()
        frames[on] = pygame.image.tobytes(game.screen, "RGB")
        centre = game.screen.get_at((width // 2, half - 40))[:3]   # clear of the crosshair
        edge = game.screen.get_at((1, half))[:3]
        assert edge == (0, 0, 0)                      # outside the cone, 2 tiles away
        assert (centre == (0, 0, 0)) is (not on)      # the wall ahead shows only in the beam
    assert frames[False] != frames[True]
