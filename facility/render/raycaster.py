"""The column renderer.

For each screen column a ray walks the grid (DDA). Along the way it draws, front to back:
floor, step risers, roof, then the wall or door that ends the ray. (yt, yb) is the shrinking
range of screen rows not yet covered by nearer geometry.

Screen y of a point at height z and perpendicular distance t:
    y = half + (eye - z) * height / t

This is the hot loop of the game. It deliberately reads flat arrays through local names and
calls closures instead of methods; keep abstractions out of it. All float maths is in world
coordinates; only the integer tile index is relative to the active window.
"""
from __future__ import annotations

import math

import pygame

from ..config import DisplayConfig, RenderConfig, WorldConfig
from ..world.tiles import KIND_OPEN, KIND_WALL
from ..world.window import ActiveWindow
from .backdrop import Backdrop
from .camera import Camera
from .lighting import DistanceFog
from .textures import TextureLibrary


def _make_draw_strip(tex_size: int, scale: int):
    transform_scale = pygame.transform.scale

    def draw_strip(screen, tex, tex_x, x, y_top, y_bot, v0, v1, yt, yb):
        """Draw one vertical slice of a textured face.
        (y_top..y_bot) is where the whole face lands on screen, (v0..v1) is which part of the
        texture (0..1 top to bottom) it shows, and (yt..yb) is the still-visible window.
        Only the visible part of the texture is scaled, so huge close-up walls stay cheap."""
        top = int(y_top)
        bot = int(y_bot)
        full = bot - top
        if full <= 0:
            return
        a = top if top > yt else yt
        b = bot if bot < yb else yb
        if b <= a:
            return
        base = v0 * tex_size
        span = (v1 - v0) * tex_size
        sy = int(base + (a - top) / full * span)
        sh = int(base + (b - top) / full * span) - sy
        if sh < 1:
            sh = 1
        if sy < 0:
            sy = 0
        if sy + sh > tex_size:
            sy = max(0, tex_size - sh)
            sh = min(sh, tex_size)
        strip = tex.subsurface((tex_x, sy, 1, sh))
        screen.blit(transform_scale(strip, (scale, b - a)), (x, a))

    return draw_strip


def _make_flush_floor(half: int, height: int, scale: int):
    def flush_floor(screen, floors, x, fid, f, t0, t1, eye, yt, yb):
        """Draw the floor seen between ray distances t0 and t1. Returns the new bottom limit."""
        d = eye - f
        if d < 0.05:
            d = 0.05
        y_far = half + d * height / t1
        if fid:                                   # id 0 is already in the backdrop
            y_near = half + d * height / t0 if t0 > 1e-4 else 1e9
            a = int(y_far)
            if a < yt:
                a = yt
            b = int(y_near) + 1
            if b > yb:
                b = yb
            if b > a:
                screen.blit(floors[fid], (x, a), (0, a, scale, b - a))
        y_far = int(y_far)
        return y_far if y_far < yb else yb

    return flush_floor


def _make_flush_roof(half: int, height: int, scale: int, ceil_h: float):
    def flush_roof(screen, roof, x, t0, t1, eye, yt, yb):
        """Draw the roof seen between ray distances t0 and t1. Returns the new top limit."""
        d = (ceil_h - eye) * height
        y_far = half - d / t1
        y_near = half - d / t0 if t0 > 1e-4 else -1e9
        a = int(y_near)
        if a < yt:
            a = yt
        b = int(y_far) + 1
        if b > yb:
            b = yb
        if b > a:
            screen.blit(roof, (x, a), (0, a, scale, b - a))
        y_far = int(y_far)
        return y_far if y_far > yt else yt

    return flush_roof


class Raycaster:
    def __init__(self, display: DisplayConfig, world: WorldConfig, render: RenderConfig,
                 lighting: DistanceFog, textures: TextureLibrary, backdrop: Backdrop,
                 window: ActiveWindow) -> None:
        self._display = display
        self._world = world
        self._render = render
        self._lighting = lighting
        self._textures = textures
        self._backdrop = backdrop
        self._window = window
        self._draw_strip = _make_draw_strip(render.tex_size, display.scale)
        self._flush_floor = _make_flush_floor(display.half, display.height, display.scale)
        self._flush_roof = _make_flush_roof(display.half, display.height, display.scale, world.ceil_h)
        self._riser = textures.role("riser")
        self._door = textures.role("door")
        self._lintel = textures.role("lintel")

    def new_depth_buffer(self) -> list[float]:
        return [self._render.max_dist] * self._display.num_rays

    def render(self, screen: pygame.Surface, camera: Camera, zbuf: list[float]) -> None:
        """Draws the world and fills zbuf with the wall distance of every ray."""
        display, world, window = self._display, self._world, self._window
        HEIGHT, HALF, SCALE, NUM_RAYS = display.height, display.half, display.scale, display.num_rays
        TEX_SIZE = self._render.tex_size
        MAX_DIST = self._render.max_dist
        CEIL_H, DOOR_H = world.ceil_h, world.door_h
        LVL_SCALE = self._lighting.level_scale
        MAX_LVL = self._lighting.shade_levels - 1
        draw_strip, flush_floor, flush_roof = self._draw_strip, self._flush_floor, self._flush_roof
        floor = math.floor

        textures = self._textures.shaded
        riser_tex, door_tex, lintel_tex = textures[self._riser], textures[self._door], textures[self._lintel]
        floors = self._backdrop.floor_strips
        roof = self._backdrop.roof_strip

        px, py = camera.x, camera.y
        eye = camera.eye
        dirx, diry = camera.dir_x, camera.dir_y
        plx, ply = camera.plane_x, camera.plane_y
        ceil_d = (CEIL_H - eye) * HEIGHT

        W = window.w
        kind, state, fid_a, fh_a, hc_a = window.kind, window.state, window.floor_id, window.height, window.roof
        wall_tex, door_open = window.wall_tex, window.door_open
        start = (int(py) - window.oy) * W + int(px) - window.ox
        s_state, s_fid, s_f, s_c = state[start], fid_a[start], fh_a[start], hc_a[start]
        max_steps = W + window.h + 8

        # Banded lighting (a flashlight cone): each column picks its own darkness.
        cols = self._lighting.column_bands(NUM_RAYS)
        if cols is not None:
            band_scale = [band.level_scale for band in self._lighting.bands]
            band_strips = self._backdrop.band_strips

        for i in range(NUM_RAYS):
            if cols is not None:
                LVL_SCALE = band_scale[cols[i]]
                floors, roof = band_strips[cols[i]]
            cam_x = 2.0 * i / NUM_RAYS - 1.0
            rdx = dirx + plx * cam_x
            rdy = diry + ply * cam_x
            x = i * SCALE

            ddx = abs(1.0 / rdx) if rdx else 1e30     # ray length between x-gridlines
            ddy = abs(1.0 / rdy) if rdy else 1e30
            if rdx < 0:
                step_x, side_x = -1, (px - int(px)) * ddx
            else:
                step_x, side_x = 1, (int(px) + 1.0 - px) * ddx
            if rdy < 0:
                step_y, side_y = -W, (py - int(py)) * ddy
            else:
                step_y, side_y = W, (int(py) + 1.0 - py) * ddy

            idx = start
            cur_s, cur_fid, cur_f, cur_c = s_state, s_fid, s_f, s_c
            ft0 = ct0 = 0.0
            yt, yb = 0, HEIGHT
            zbuf[i] = MAX_DIST

            for _ in range(max_steps):
                # ---- DDA: step to the next gridline. t1 = perpendicular distance to it
                if side_x < side_y:
                    t1 = side_x
                    side_x += ddx
                    idx += step_x
                    side = 0
                else:
                    t1 = side_y
                    side_y += ddy
                    idx += step_y
                    side = 1
                if t1 < 1e-4:
                    t1 = 1e-4

                k = kind[idx]
                if k == KIND_OPEN:
                    s = state[idx]
                    if s == cur_s:
                        continue                      # same floor/roof: nothing to draw yet
                    nfid = fid_a[idx]
                    nf = fh_a[idx]
                    nc = hc_a[idx]
                    if nfid != cur_fid or nf != cur_f:
                        yb = flush_floor(screen, floors, x, cur_fid, cur_f, ft0, t1, eye, yt, yb)
                        if nf > cur_f:                # a step up: draw the riser face
                            lvl = int(t1 * LVL_SCALE)
                            if lvl > MAX_LVL:
                                lvl = MAX_LVL
                            wx = (py + t1 * rdy) if side == 0 else (px + t1 * rdx)
                            tx = int((wx - floor(wx)) * TEX_SIZE)
                            if (side == 0 and rdx > 0) or (side == 1 and rdy < 0):
                                tx = TEX_SIZE - 1 - tx
                            y_top = HALF + (eye - nf) * HEIGHT / t1
                            y_bot = HALF + (eye - cur_f) * HEIGHT / t1
                            draw_strip(screen, riser_tex[side][lvl], tx, x, y_top, y_bot, 0.0, 1.0, yt, yb)
                            if int(y_top) < yb:
                                yb = int(y_top)
                        ft0 = t1
                        cur_fid, cur_f = nfid, nf
                    if nc != cur_c:
                        if cur_c:
                            yt = flush_roof(screen, roof, x, ct0, t1, eye, yt, yb)
                        ct0 = t1
                        cur_c = nc
                    cur_s = s
                    continue

                # ---- the ray reached a wall or a door: finish floor and roof up to here
                yb = flush_floor(screen, floors, x, cur_fid, cur_f, ft0, t1, eye, yt, yb)
                if cur_c:
                    yt = flush_roof(screen, roof, x, ct0, t1, eye, yt, yb)

                lvl = int(t1 * LVL_SCALE)
                if lvl > MAX_LVL:
                    lvl = MAX_LVL
                wx = (py + t1 * rdy) if side == 0 else (px + t1 * rdx)
                tx = int((wx - floor(wx)) * TEX_SIZE)
                if (side == 0 and rdx > 0) or (side == 1 and rdy < 0):
                    tx = TEX_SIZE - 1 - tx

                if k == KIND_WALL:
                    y_top = HALF - ceil_d / t1
                    y_bot = HALF + (eye - cur_f) * HEIGHT / t1
                    draw_strip(screen, textures[wall_tex[idx]][side][lvl], tx, x, y_top, y_bot,
                               0.0, (CEIL_H - cur_f) / CEIL_H, yt, yb)
                    zbuf[i] = t1
                    break

                # Door: a lintel above the opening plus a shutter that slides up into it
                o = door_open[idx]
                z_lintel = cur_f + DOOR_H
                y_l_top = HALF - ceil_d / t1
                y_l_bot = HALF + (eye - z_lintel) * HEIGHT / t1
                draw_strip(screen, lintel_tex[side][lvl], tx, x, y_l_top, y_l_bot,
                           0.0, (CEIL_H - z_lintel) / CEIL_H, yt, yb)
                z_panel = cur_f + o * DOOR_H
                y_p_bot = HALF + (eye - z_panel) * HEIGHT / t1
                if o < 0.995:
                    draw_strip(screen, door_tex[side][lvl], tx, x, y_l_bot, y_p_bot, o, 1.0, yt, yb)
                if int(y_p_bot) > yt:
                    yt = int(y_p_bot)
                if yt >= yb:
                    zbuf[i] = t1                      # closed door: nothing visible beyond it
                    break
                ft0 = ct0 = t1                        # keep going through the open doorway
                cur_fid, cur_f, cur_c, cur_s = fid_a[idx], fh_a[idx], hc_a[idx], state[idx]
