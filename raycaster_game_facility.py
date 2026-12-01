"""
2.5D raycasting game: night-time facility compound (pure Pygame, no assets).

Run:    pip install pygame-ce      (or pygame)
        python raycaster_game.py

Controls:
    W/S or Up/Down   move forward/back
    A/D              strafe
    Left/Right/mouse turn
    Shift            sprint
    E                open / close doors
    Tab              toggle minimap
    Esc              quit

What's new in this version
    - Open yard outside (night sky that scrolls as you turn) and a fully roofed facility
    - Per-tile floor heights: real stairs (with risers), a raised control deck you can
      walk off the edge of, and eye height that follows the floor
    - Sliding shutter doors (E), plus doorless openings; rooms with and without doors
    - Whole level is loaded at startup (nothing is streamed in when a door opens)
    - Still the same DDA raycaster: one ray per column group, perpendicular distance

Edit the LEVEL strings to change the map. Legend is just above LEVEL.
"""
import math
import random
import sys

import pygame

# ----------------------------------------------------------------- settings
WIDTH, HEIGHT = 960, 600
HALF = HEIGHT // 2
FPS = 60
SCALE = 2                      # screen pixels per ray (1 = sharpest, slowest)
NUM_RAYS = WIDTH // SCALE
FOV = math.radians(66)
PLANE_LEN = math.tan(FOV / 2)

MOVE_SPEED = 3.0               # tiles / second
SPRINT_MULT = 1.7
ROT_SPEED = 2.2                # radians / second (keyboard)
MOUSE_SENS = 0.0025            # radians / pixel
PLAYER_RADIUS = 0.2

EYE_H = 0.5                    # eye height above the floor you stand on (wall units)
CEIL_H = 1.4                   # roof height; walls are this tall
DOOR_H = 0.95                  # door opening height (a lintel fills the rest)
MAX_STEP = 0.12                # tallest step you can walk up (stairs are 0.1 each)
DOOR_SPEED = 1.6               # door open/close speed (fraction / second)

TEX_SIZE = 64
SHADE_LEVELS = 16
MAX_DIST = 16.0                # distance at which fog is darkest
LVL_SCALE = SHADE_LEVELS / MAX_DIST

# ----------------------------------------------------------------- level
# Walls (solid):  1 brick   2 concrete   3 lab tile   4 wood   5 hedge
#                 6 metal   9 window panel            (7, 8 are riser/door art)
# Floors:   ,  grass (outdoors)      :  pavement (outdoors)
#           .  concrete (indoors)    r  carpet      l  lab floor
#           P  raised deck (0.4 high)
# Stairs:   a b c d  = floor heights 0.1 0.2 0.3 0.4 (walk a -> d to climb)
# D = sliding door (press E).  Anything indoors gets a roof; outdoors is open sky.
LEVEL = [
    '5555555555555555555555555555555555555555',
    '5,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,5',
    '5,,,,,,,,,5,,,,,,,,,,,,,,,,,,,5,,,,,,,,5',
    '5,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,5',
    '5,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,5',
    '5,,,,,,,666666666666666666666666,,,,,,,5',
    '5,,,,,,,6lllll3PPPPPPPPPP2.....6,,,,,,,5',
    '5,,,,,,,6lllll3PPPPPPPPPP2...3.6,,,,,,,5',
    '5,,,,,,,6l44ll3PPPPPPPPPP2...3.6,,,,,,,5',
    '5,,,,,,,6lllll3....dd....2...3.6,,,,,,,5',
    '5,,,,,,,6lllllD....cc....D.....6,,,,,,,5',
    '5,,,,,,,6333333....bb....2.....6,,,,,,,5',
    '5,,,,,,,6rrrrr4....aa....2222226,,,5,,,5',
    '5,,,,,,,6rrrrr4.2......2.4rrrrr6,,,5,,,5',
    '5,,,,,,,6rrrrrr..........4rr44r6,,,,,,,5',
    '5,,,,5,,6rrrrr4..........rrrrrr6,,,,,,,5',
    '5,,,,5,,6rrrrr4rrrrrrrrrr4rrrrr6,,,,,,,5',
    '5,,,,,,,6111111rr2rrrr2rr4rrrrr6,,,,,,,5',
    '5,,,,,,,6.....1rrrrrrr44r4rrrrr6,,,,,,,5',
    '5,,,,,,,6.11...rrrrrrrrrr1111116,,,,,,,5',
    '5,,,,,,,6.1...1rrrrrrrrrrD.....6,,,,,,,5',
    '5,,,,,,,6.....1rrrrrrrrrr1.....6,,,,,,,5',
    '5,,,,,,,66669999999DD99999996666,,,,,,,5',
    '5,,,,,,,,,,,,,,,,::::::,,,,,,,,,,,,,,,,5',
    '5,,,,,,,,2,,,,,5,,,::,,,5,,,,,2,,,,,,,,5',
    '5,,,,,,,,,,,55,,,,,::,,,,,55,,,,,,,,,,,5',
    '5,,,5,,,,,,,,,,,,,,::,,,,,,,,,,,,,,,5,,5',
    '5,,,,,,,,,,,,,,,,2,::,2,,,,,,,,,,,,,,,,5',
    '5,,,,,,,,,,,,,,,,,,::,,,,,,,,,,,,,,,,,,5',
    '5555555555555555555555555555555555555555',
]

SPAWN = (20.0, 27.0, -math.pi / 2)    # x, y, angle (facing north, toward the entrance)

MAP_H = len(LEVEL)
MAP_W = len(LEVEL[0])
N_TILES = MAP_W * MAP_H

# (floor texture id, floor height, has roof) for every walkable character
OPEN_TILES = {
    ",": (0, 0.0, False), ":": (1, 0.0, False),
    ".": (2, 0.0, True), "r": (3, 0.0, True), "l": (4, 0.0, True),
    "P": (5, 0.4, True),
    "a": (2, 0.1, True), "b": (2, 0.2, True), "c": (2, 0.3, True), "d": (2, 0.4, True),
    "D": (2, 0.0, True),
}
STAIR_CHARS = "abcd"

# Flat per-tile arrays: indexing a flat list is much faster than map[y][x] in the ray loop
KIND = [0] * N_TILES        # 0 open, 1 solid wall, 2 door
WALLTEX = [0] * N_TILES
FH = [0.0] * N_TILES        # floor height
FID = [0] * N_TILES         # floor texture id
HC = [False] * N_TILES      # has roof?
STATE = [0] * N_TILES       # unique id per (floor id, floor height, roof) combo
CHAR = [" "] * N_TILES
DOOR_O = [0.0] * N_TILES    # door open fraction 0..1
DOOR_T = [0] * N_TILES      # door target 0 closed / 1 open
DOOR_IDX = []

_state_ids = {}
for _y, _row in enumerate(LEVEL):
    assert len(_row) == MAP_W, f"row {_y} has length {len(_row)}, expected {MAP_W}"
    for _x, _ch in enumerate(_row):
        _i = _y * MAP_W + _x
        CHAR[_i] = _ch
        if _ch in "123456789":
            KIND[_i] = 1
            WALLTEX[_i] = int(_ch)
        else:
            _fid, _fh, _hc = OPEN_TILES[_ch]     # unknown character -> KeyError (good)
            FID[_i], FH[_i], HC[_i] = _fid, _fh, _hc
            STATE[_i] = _state_ids.setdefault((_fid, _fh, _hc), len(_state_ids))
            if _ch == "D":
                KIND[_i] = 2
                DOOR_IDX.append(_i)
# The border must be solid so rays always terminate
for _x in range(MAP_W):
    assert KIND[_x] == 1 and KIND[(MAP_H - 1) * MAP_W + _x] == 1
for _y in range(MAP_H):
    assert KIND[_y * MAP_W] == 1 and KIND[_y * MAP_W + MAP_W - 1] == 1


# ----------------------------------------------------------------- textures
def _clamp(v):
    return max(0, min(255, v))


def make_brick(base, mortar):
    s = pygame.Surface((TEX_SIZE, TEX_SIZE))
    s.fill(mortar)
    rows, brick_h, brick_w = 8, TEX_SIZE // 8, TEX_SIZE // 2
    for r in range(rows):
        off = (brick_w // 2) if r % 2 else 0
        for c in range(-1, 3):
            v = random.randint(-18, 18)
            col = tuple(_clamp(b + v) for b in base)
            pygame.draw.rect(s, col, (c * brick_w + off + 1, r * brick_h + 1, brick_w - 2, brick_h - 2))
    return s


def make_stone(base):
    s = pygame.Surface((TEX_SIZE, TEX_SIZE))
    for y in range(TEX_SIZE):
        for x in range(TEX_SIZE):
            v = random.randint(-14, 14)
            s.set_at((x, y), tuple(_clamp(b + v) for b in base))
    for gx in range(0, TEX_SIZE, 32):          # concrete panel seams
        pygame.draw.line(s, (60, 60, 66), (gx, 0), (gx, TEX_SIZE - 1))
    pygame.draw.line(s, (60, 60, 66), (0, 0), (TEX_SIZE - 1, 0))
    return s


def make_tiles(a, b):
    s = pygame.Surface((TEX_SIZE, TEX_SIZE))
    t = TEX_SIZE // 4
    for y in range(4):
        for x in range(4):
            pygame.draw.rect(s, a if (x + y) % 2 == 0 else b, (x * t, y * t, t, t))
            pygame.draw.rect(s, (20, 20, 30), (x * t, y * t, t, t), 1)
    return s


def make_planks(base):
    s = pygame.Surface((TEX_SIZE, TEX_SIZE))
    pw = TEX_SIZE // 4
    for i in range(4):
        v = random.randint(-14, 14)
        col = tuple(_clamp(b + v) for b in base)
        pygame.draw.rect(s, col, (i * pw, 0, pw, TEX_SIZE))
        pygame.draw.line(s, (30, 20, 10), (i * pw, 0), (i * pw, TEX_SIZE))
        for _ in range(10):
            gx = i * pw + random.randrange(pw)
            gy = random.randrange(TEX_SIZE - 8)
            pygame.draw.line(s, tuple(max(0, c - 25) for c in col), (gx, gy), (gx, gy + random.randint(3, 8)))
    return s


def make_hedge():
    s = pygame.Surface((TEX_SIZE, TEX_SIZE))
    for y in range(TEX_SIZE):
        for x in range(TEX_SIZE):
            v = random.randint(-30, 22)
            s.set_at((x, y), (_clamp(28 + v // 2), _clamp(78 + v), _clamp(34 + v // 2)))
    for _ in range(70):                          # leaf clumps
        x, y = random.randrange(TEX_SIZE), random.randrange(TEX_SIZE)
        c = random.choice(((20, 56, 24), (46, 112, 48), (34, 90, 38)))
        pygame.draw.circle(s, c, (x, y), random.randint(2, 4))
    return s


def make_metal():
    s = pygame.Surface((TEX_SIZE, TEX_SIZE))
    s.fill((92, 100, 112))
    for py_ in range(0, TEX_SIZE, 32):
        for px_ in range(0, TEX_SIZE, 32):
            pygame.draw.rect(s, (104, 112, 125), (px_ + 1, py_ + 1, 30, 30))
            pygame.draw.rect(s, (58, 63, 72), (px_, py_, 32, 32), 1)
            for cx, cy in ((px_ + 4, py_ + 4), (px_ + 27, py_ + 4), (px_ + 4, py_ + 27), (px_ + 27, py_ + 27)):
                pygame.draw.circle(s, (70, 75, 84), (cx, cy), 1)
    for v in range(40, 54, 3):                   # vent slats
        pygame.draw.line(s, (50, 54, 62), (36, v), (56, v))
    pygame.draw.rect(s, (0, 170, 190), (0, 30, TEX_SIZE, 2))   # teal accent stripe
    return s


def make_window():
    s = pygame.Surface((TEX_SIZE, TEX_SIZE))
    s.fill((126, 128, 136))
    pygame.draw.rect(s, (24, 40, 62), (5, 12, 54, 32))
    for k in range(-30, 60, 14):                  # glass reflections
        pygame.draw.line(s, (60, 90, 120), (5 + k, 44), (5 + k + 26, 12))
    pygame.draw.line(s, (255, 214, 120), (8, 40), (30, 40))   # warm light inside
    pygame.draw.rect(s, (70, 72, 80), (5, 12, 54, 32), 2)
    pygame.draw.line(s, (70, 72, 80), (32, 12), (32, 44), 2)
    return s


def make_riser():
    s = pygame.Surface((TEX_SIZE, TEX_SIZE))
    s.fill((74, 76, 86))
    for y in range(TEX_SIZE):
        for x in range(TEX_SIZE):
            if y < 14:                            # hazard nosing on the step edge
                s.set_at((x, y), (230, 190, 30) if ((x + y) // 6) % 2 else (30, 30, 34))
            elif y % 8 == 0:
                s.set_at((x, y), (56, 58, 66))
    return s


def make_door():
    s = pygame.Surface((TEX_SIZE, TEX_SIZE))
    s.fill((84, 94, 108))
    for y in range(0, TEX_SIZE, 6):               # shutter ribs
        pygame.draw.line(s, (56, 62, 74), (0, y), (TEX_SIZE, y))
        pygame.draw.line(s, (112, 122, 136), (0, y + 1), (TEX_SIZE, y + 1))
    for y in range(TEX_SIZE - 8, TEX_SIZE):       # hazard stripe along the bottom edge
        for x in range(TEX_SIZE):
            s.set_at((x, y), (230, 190, 30) if ((x + y) // 6) % 2 else (30, 30, 34))
    pygame.draw.circle(s, (210, 40, 40), (32, 24), 4)           # status light
    pygame.draw.rect(s, (40, 44, 52), (0, 0, TEX_SIZE, TEX_SIZE), 2)
    return s


def build_textures():
    random.seed(7)
    base = {
        1: make_brick((150, 60, 50), (70, 65, 60)),
        2: make_stone((128, 128, 134)),
        3: make_tiles((50, 90, 150), (70, 120, 190)),
        4: make_planks((140, 100, 60)),
        5: make_hedge(),
        6: make_metal(),
        7: make_riser(),
        8: make_door(),
        9: make_window(),
    }
    # Pre-shade every texture: [tex_id][side][level] -> Surface. Done once, so the
    # ray loop never has to tint anything.
    cache = {}
    for tid, surf in base.items():
        cache[tid] = []
        for side in (0, 1):
            levels = []
            for lvl in range(SHADE_LEVELS):
                f = 1.0 - (lvl / SHADE_LEVELS) * 0.93
                if side == 1:
                    f *= 0.72                     # darker N/S faces sell the 3D look
                v = int(255 * f)
                shaded = surf.copy()
                shaded.fill((v, v, v), special_flags=pygame.BLEND_RGB_MULT)
                levels.append(shaded.convert())
            cache[tid].append(levels)
    return cache


def make_orb(color):
    size = 64
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    cx = cy = size // 2
    for r in range(size // 2, 0, -1):
        t = r / (size // 2)
        alpha = int(255 * (1 - t) ** 0.7)
        c = tuple(min(255, int(ch * (1.2 - t * 0.6))) for ch in color)
        pygame.draw.circle(s, (*c, alpha), (cx, cy), r)
    pygame.draw.circle(s, (255, 255, 255, 230), (cx - 8, cy - 8), 5)
    return s.convert_alpha()


# ----------------------------------------------------------------- backdrop
SKY_W = int(WIDTH * math.tau / FOV)      # sky is a full 360 degree strip


def make_sky():
    sky = pygame.Surface((SKY_W, HALF))
    for y in range(HALF):
        t = y / HALF
        glow = t ** 4
        col = (int(6 + 58 * t ** 1.4 + 70 * glow), int(8 + 60 * t ** 1.4 + 38 * glow), int(28 + 78 * t ** 1.4 + 30 * glow))
        sky.fill(col, (0, y, SKY_W, 1))
    rng = random.Random(11)
    for _ in range(900):                  # stars, thinning out toward the horizon
        x = rng.randrange(SKY_W)
        y = int((rng.random() ** 1.6) * HALF * 0.9)
        b = rng.randint(120, 255)
        sky.set_at((x, y), (b, b, min(255, b + 10)))
    mx, my = int(SKY_W * 0.30), int(HALF * 0.28)
    for r, col in ((46, (26, 32, 62)), (34, (40, 48, 82)), (24, (70, 80, 110))):
        pygame.draw.circle(sky, col, (mx, my), r)
    pygame.draw.circle(sky, (232, 232, 214), (mx, my), 17)
    pygame.draw.circle(sky, (206, 206, 190), (mx - 5, my - 3), 4)
    pygame.draw.circle(sky, (206, 206, 190), (mx + 6, my + 5), 3)
    return sky.convert()


def make_ground():
    g = pygame.Surface((WIDTH, HALF))
    for y in range(HALF):
        t = y / HALF
        g.fill((int(12 + 18 * t), int(26 + 34 * t), int(16 + 12 * t)), (0, y, WIDTH, 1))
    return g.convert()


FLOOR_COLORS = {1: (128, 128, 134), 2: (118, 121, 128), 3: (140, 46, 52),
                4: (158, 182, 192), 5: (74, 90, 118)}
ROOF_COLOR = (84, 88, 100)


def make_floor_strip(color):
    """A SCALE-pixel-wide strip whose brightness fades with screen row (= distance)."""
    s = pygame.Surface((SCALE, HEIGHT))
    for y in range(HALF, HEIGHT):
        t = (EYE_H * HEIGHT) / (y - HALF + 0.5)
        f = max(0.08, 1.0 - t / MAX_DIST)
        s.fill(tuple(int(c * f) for c in color), (0, y, SCALE, 1))
    return s.convert()


def make_roof_strip():
    s = pygame.Surface((SCALE, HEIGHT))
    for y in range(HALF):
        t = ((CEIL_H - EYE_H) * HEIGHT) / (HALF - y + 0.5)
        f = max(0.08, 1.0 - t / MAX_DIST)
        s.fill(tuple(int(c * f) for c in ROOF_COLOR), (0, y, SCALE, 1))
    return s.convert()


def build_assets():
    return {
        "textures": build_textures(),
        "sky": make_sky(),
        "ground": make_ground(),
        "floors": {fid: make_floor_strip(c) for fid, c in FLOOR_COLORS.items()},
        "roof": make_roof_strip(),
        "orb_sprites": [make_orb((255, 200, 60)), make_orb((80, 200, 255)), make_orb((255, 90, 160))],
    }


# ----------------------------------------------------------------- doors
def doors_in_front(player, reach=1.8):
    """Doors the player is close to and roughly facing, nearest first."""
    dx, dy = player.dir
    found = []
    for idx in DOOR_IDX:
        vx = idx % MAP_W + 0.5 - player.x
        vy = idx // MAP_W + 0.5 - player.y
        d = math.hypot(vx, vy)
        if d < reach and (d < 0.6 or (vx * dx + vy * dy) / d > 0.35):
            found.append((d, idx))
    found.sort()
    return found


def toggle_doors(player):
    found = doors_in_front(player)
    if not found:
        return
    new_target = 0 if DOOR_T[found[0][1]] else 1
    here = int(player.y) * MAP_W + int(player.x)
    for _, idx in found:
        if new_target == 0 and idx == here:
            continue                      # never close a door on yourself
        DOOR_T[idx] = new_target


def update_doors(dt, player):
    here = int(player.y) * MAP_W + int(player.x)
    for idx in DOOR_IDX:
        if idx == here:
            DOOR_T[idx] = 1               # stay open while you stand in the doorway
        o = DOOR_O[idx]
        t = DOOR_T[idx]
        if o < t:
            DOOR_O[idx] = min(t, o + DOOR_SPEED * dt)
        elif o > t:
            DOOR_O[idx] = max(t, o - DOOR_SPEED * dt)


# ----------------------------------------------------------------- game objects
class Player:
    def __init__(self, x, y, angle=0.0):
        self.x, self.y, self.angle = x, y, angle % math.tau
        self.eye = EYE_H + FH[int(y) * MAP_W + int(x)]

    @property
    def dir(self):
        return math.cos(self.angle), math.sin(self.angle)

    @property
    def plane(self):
        return -math.sin(self.angle) * PLANE_LEN, math.cos(self.angle) * PLANE_LEN

    def blocked(self, x, y):
        """True if a circle of PLAYER_RADIUS at (x, y) hits a wall, a shut door, or a step too tall."""
        cur_f = FH[int(self.y) * MAP_W + int(self.x)]
        r = PLAYER_RADIUS
        for cx in (x - r, x + r):
            for cy in (y - r, y + r):
                tx, ty = int(cx), int(cy)
                if not (0 <= tx < MAP_W and 0 <= ty < MAP_H):
                    return True
                i = ty * MAP_W + tx
                k = KIND[i]
                if k == 1 or (k == 2 and DOOR_O[i] < 0.85):
                    return True
                if FH[i] - cur_f > MAX_STEP:       # can climb stairs, not sheer ledges
                    return True
        return False

    def move(self, dx, dy):
        # Axis-separated checks give wall sliding for free.
        if not self.blocked(self.x + dx, self.y):
            self.x += dx
        if not self.blocked(self.x, self.y + dy):
            self.y += dy

    def update(self, dt, keys, mouse_dx):
        self.angle = (self.angle + mouse_dx * MOUSE_SENS) % math.tau
        if keys[pygame.K_LEFT]:
            self.angle = (self.angle - ROT_SPEED * dt) % math.tau
        if keys[pygame.K_RIGHT]:
            self.angle = (self.angle + ROT_SPEED * dt) % math.tau

        dirx, diry = self.dir
        speed = MOVE_SPEED * (SPRINT_MULT if keys[pygame.K_LSHIFT] else 1.0) * dt
        mx = my = 0.0
        if keys[pygame.K_w] or keys[pygame.K_UP]:
            mx += dirx; my += diry
        if keys[pygame.K_s] or keys[pygame.K_DOWN]:
            mx -= dirx; my -= diry
        if keys[pygame.K_d]:
            mx -= diry; my += dirx
        if keys[pygame.K_a]:
            mx += diry; my -= dirx
        length = math.hypot(mx, my)
        if length:
            self.move(mx / length * speed, my / length * speed)

        # Eye follows the floor smoothly (stair climbing, stepping off the deck)
        target = EYE_H + FH[int(self.y) * MAP_W + int(self.x)]
        self.eye += (target - self.eye) * min(1.0, 12.0 * dt)


class Orb:
    def __init__(self, x, y, sprite):
        self.x, self.y, self.sprite = x, y, sprite
        self.floor = FH[int(y) * MAP_W + int(x)]
        self.phase = random.random() * math.tau
        self.collected = False


def reachable_tiles(x0, y0):
    """Flood fill of tiles the player can actually walk to (respects step height)."""
    seen = {(x0, y0)}
    stack = [(x0, y0)]
    while stack:
        x, y = stack.pop()
        here = FH[y * MAP_W + x]
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < MAP_W and 0 <= ny < MAP_H and (nx, ny) not in seen:
                j = ny * MAP_W + nx
                if KIND[j] == 1 or FH[j] - here > MAX_STEP:
                    continue
                seen.add((nx, ny))
                stack.append((nx, ny))
    return seen


# (x0, y0, x1, y1) rectangle, how many orbs to put in it
ORB_ZONES = [
    ((15, 6, 24, 8), 3),     # control deck (up the stairs)
    ((9, 6, 13, 10), 1),     # lab (door)
    ((9, 12, 13, 16), 1),    # office (open doorway)
    ((9, 18, 13, 21), 2),    # storage (open doorway)
    ((26, 6, 30, 11), 2),    # server room (door)
    ((26, 13, 30, 18), 1),   # east office (open doorway)
    ((26, 20, 30, 21), 1),   # closet (door)
    ((15, 9, 24, 21), 4),    # atrium + lobby
    ((1, 23, 38, 28), 2),    # south yard
    ((1, 5, 6, 22), 1),      # west yard
    ((33, 5, 38, 22), 1),    # east yard
    ((1, 1, 38, 3), 1),      # north yard
]


def place_orbs(sprites):
    rng = random.Random(5)
    ok = reachable_tiles(int(SPAWN[0]), int(SPAWN[1]))
    orbs = []
    for (x0, y0, x1, y1), count in ORB_ZONES:
        cands = [(x, y) for (x, y) in ok
                 if x0 <= x <= x1 and y0 <= y <= y1
                 and KIND[y * MAP_W + x] == 0 and CHAR[y * MAP_W + x] not in STAIR_CHARS]
        rng.shuffle(cands)
        placed = 0
        for (x, y) in cands:
            if placed == count:
                break
            if all(math.hypot(x - o.x + 0.5, y - o.y + 0.5) > 2.5 for o in orbs):
                orbs.append(Orb(x + 0.5, y + 0.5, rng.choice(sprites)))
                placed += 1
    return orbs


# ----------------------------------------------------------------- renderer
def draw_background(screen, assets, angle):
    off = int(angle / math.tau * SKY_W) % SKY_W
    sky = assets["sky"]
    screen.blit(sky, (-off, 0))
    if off + WIDTH > SKY_W:
        screen.blit(sky, (SKY_W - off, 0))
    screen.blit(assets["ground"], (0, HALF))


def draw_strip(screen, tex, tex_x, x, y_top, y_bot, v0, v1, yt, yb):
    """
    Draw one vertical slice of a textured face.
    (y_top..y_bot) is where the whole face lands on screen, (v0..v1) is which part of the
    texture (0..1 top to bottom) it shows, and (yt..yb) is the still-visible window.
    Only the visible part of the texture is scaled, so huge close-up walls stay cheap.
    """
    top = int(y_top)
    bot = int(y_bot)
    full = bot - top
    if full <= 0:
        return
    a = top if top > yt else yt
    b = bot if bot < yb else yb
    if b <= a:
        return
    base = v0 * TEX_SIZE
    span = (v1 - v0) * TEX_SIZE
    sy = int(base + (a - top) / full * span)
    sh = int(base + (b - top) / full * span) - sy
    if sh < 1:
        sh = 1
    if sy < 0:
        sy = 0
    if sy + sh > TEX_SIZE:
        sy = max(0, TEX_SIZE - sh)
        sh = min(sh, TEX_SIZE)
    strip = tex.subsurface((tex_x, sy, 1, sh))
    screen.blit(pygame.transform.scale(strip, (SCALE, b - a)), (x, a))


def flush_floor(screen, floors, x, fid, f, t0, t1, eye, yt, yb):
    """Draw the floor seen between ray distances t0 and t1. Returns the new bottom limit."""
    d = eye - f
    if d < 0.05:
        d = 0.05
    y_far = HALF + d * HEIGHT / t1
    if fid:                                   # id 0 (grass) is already in the backdrop
        y_near = HALF + d * HEIGHT / t0 if t0 > 1e-4 else 1e9
        a = int(y_far)
        if a < yt:
            a = yt
        b = int(y_near) + 1
        if b > yb:
            b = yb
        if b > a:
            screen.blit(floors[fid], (x, a), (0, a, SCALE, b - a))
    y_far = int(y_far)
    return y_far if y_far < yb else yb


def flush_roof(screen, roof, x, t0, t1, eye, yt, yb):
    """Draw the roof seen between ray distances t0 and t1. Returns the new top limit."""
    d = (CEIL_H - eye) * HEIGHT
    y_far = HALF - d / t1
    y_near = HALF - d / t0 if t0 > 1e-4 else -1e9
    a = int(y_near)
    if a < yt:
        a = yt
    b = int(y_far) + 1
    if b > yb:
        b = yb
    if b > a:
        screen.blit(roof, (x, a), (0, a, SCALE, b - a))
    y_far = int(y_far)
    return y_far if y_far > yt else yt


def cast_world(screen, player, assets, zbuf):
    """
    Column renderer. For each screen column a ray walks the grid (DDA). Along the way it
    draws, front to back: floor, step risers, roof, then the wall/door that ends the ray.
    (yt, yb) is the shrinking range of screen rows not yet covered by nearer geometry.

    Screen y of a point at height z and perpendicular distance t:
        y = HALF + (eye - z) * HEIGHT / t
    """
    textures = assets["textures"]
    floors = assets["floors"]
    roof = assets["roof"]
    px, py = player.x, player.y
    eye = player.eye
    dirx, diry = player.dir
    plx, ply = player.plane
    ceil_d = (CEIL_H - eye) * HEIGHT
    start = int(py) * MAP_W + int(px)
    s_state, s_fid, s_f, s_c = STATE[start], FID[start], FH[start], HC[start]
    kind, state, fid_a, fh_a, hc_a = KIND, STATE, FID, FH, HC
    max_steps = MAP_W + MAP_H + 8

    for i in range(NUM_RAYS):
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
            step_y, side_y = -MAP_W, (py - int(py)) * ddy
        else:
            step_y, side_y = MAP_W, (int(py) + 1.0 - py) * ddy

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
            if k == 0:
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
                        if lvl > SHADE_LEVELS - 1:
                            lvl = SHADE_LEVELS - 1
                        wx = (py + t1 * rdy) if side == 0 else (px + t1 * rdx)
                        tx = int((wx - math.floor(wx)) * TEX_SIZE)
                        if (side == 0 and rdx > 0) or (side == 1 and rdy < 0):
                            tx = TEX_SIZE - 1 - tx
                        y_top = HALF + (eye - nf) * HEIGHT / t1
                        y_bot = HALF + (eye - cur_f) * HEIGHT / t1
                        draw_strip(screen, textures[7][side][lvl], tx, x, y_top, y_bot, 0.0, 1.0, yt, yb)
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
            if lvl > SHADE_LEVELS - 1:
                lvl = SHADE_LEVELS - 1
            wx = (py + t1 * rdy) if side == 0 else (px + t1 * rdx)
            tx = int((wx - math.floor(wx)) * TEX_SIZE)
            if (side == 0 and rdx > 0) or (side == 1 and rdy < 0):
                tx = TEX_SIZE - 1 - tx

            if k == 1:
                y_top = HALF - ceil_d / t1
                y_bot = HALF + (eye - cur_f) * HEIGHT / t1
                draw_strip(screen, textures[WALLTEX[idx]][side][lvl], tx, x, y_top, y_bot,
                           0.0, (CEIL_H - cur_f) / CEIL_H, yt, yb)
                zbuf[i] = t1
                break

            # Door: a lintel above the opening plus a shutter that slides up into it
            o = DOOR_O[idx]
            z_lintel = cur_f + DOOR_H
            y_l_top = HALF - ceil_d / t1
            y_l_bot = HALF + (eye - z_lintel) * HEIGHT / t1
            draw_strip(screen, textures[6][side][lvl], tx, x, y_l_top, y_l_bot,
                       0.0, (CEIL_H - z_lintel) / CEIL_H, yt, yb)
            z_panel = cur_f + o * DOOR_H
            y_p_bot = HALF + (eye - z_panel) * HEIGHT / t1
            if o < 0.995:
                draw_strip(screen, textures[8][side][lvl], tx, x, y_l_bot, y_p_bot, o, 1.0, yt, yb)
            if int(y_p_bot) > yt:
                yt = int(y_p_bot)
            if yt >= yb:
                zbuf[i] = t1                      # closed door: nothing visible beyond it
                break
            ft0 = ct0 = t1                        # keep going through the open doorway
            cur_fid, cur_f, cur_c, cur_s = fid_a[idx], fh_a[idx], hc_a[idx], state[idx]


def draw_sprites(screen, player, orbs, zbuf, t):
    dirx, diry = player.dir
    plx, ply = player.plane
    eye = player.eye
    inv_det = 1.0 / (plx * diry - dirx * ply)

    visible = []
    for o in orbs:
        if o.collected:
            continue
        dx, dy = o.x - player.x, o.y - player.y
        tx = inv_det * (diry * dx - dirx * dy)       # sideways in camera space
        ty = inv_det * (-ply * dx + plx * dy)        # depth
        if ty > 0.15:
            visible.append((ty, tx, o))
    visible.sort(key=lambda v: -v[0])                # painter's order: far to near

    for ty, tx, o in visible:
        screen_x = int(WIDTH / 2 * (1 + tx / ty))
        unit = HEIGHT / ty                           # pixels per wall unit at this depth
        size = int(unit * 0.4)
        if size < 2 or size > 1600:
            continue
        z = o.floor + 0.24 + math.sin(t * 2.5 + o.phase) * 0.04   # hover above its floor
        x0 = screen_x - size // 2
        y0 = int(HALF - (z - eye) * unit - size / 2)

        scaled = pygame.transform.scale(o.sprite, (size, size))
        fog = max(0.18, 1.0 - ty / MAX_DIST)
        scaled.fill((int(255 * fog),) * 3 + (255,), special_flags=pygame.BLEND_RGBA_MULT)

        start = max(0, x0)
        end = min(WIDTH, x0 + size)
        for x in range(start - start % SCALE, end, SCALE):
            ray = x // SCALE
            if 0 <= ray < NUM_RAYS and ty < zbuf[ray]:
                sx = max(0, x - x0)
                w = min(SCALE, size - sx)
                if w > 0:
                    screen.blit(scaled, (x0 + sx, y0), (sx, 0, w, size))


# ----------------------------------------------------------------- minimap
MM_CELL = 5


def build_minimap():
    surf = pygame.Surface((MAP_W * MM_CELL, MAP_H * MM_CELL), pygame.SRCALPHA)
    surf.fill((0, 0, 0, 130))
    for y in range(MAP_H):
        for x in range(MAP_W):
            ch = CHAR[y * MAP_W + x]
            if ch in "123456789":
                col = (205, 205, 215, 230)
            elif ch in STAIR_CHARS:
                col = (230, 200, 90, 230)
            elif ch == "P":
                col = (90, 115, 170, 200)
            elif ch in ",:":
                col = (24, 70, 36, 120)
            elif ch == "D":
                col = (0, 0, 0, 0)
            else:
                col = (70, 72, 84, 190)
            pygame.draw.rect(surf, col, (x * MM_CELL, y * MM_CELL, MM_CELL - (1 if ch in "123456789" else 0), MM_CELL - (1 if ch in "123456789" else 0)))
    return surf


def draw_minimap(screen, base, player, orbs):
    surf = base.copy()
    for idx in DOOR_IDX:
        x, y = idx % MAP_W, idx // MAP_W
        col = (90, 255, 140, 255) if DOOR_O[idx] > 0.5 else (255, 150, 40, 255)
        pygame.draw.rect(surf, col, (x * MM_CELL, y * MM_CELL, MM_CELL, MM_CELL))
    for o in orbs:
        if not o.collected:
            pygame.draw.circle(surf, (255, 220, 80), (int(o.x * MM_CELL), int(o.y * MM_CELL)), 2)
    pxp, pyp = player.x * MM_CELL, player.y * MM_CELL
    dx, dy = player.dir
    pygame.draw.line(surf, (80, 255, 120), (pxp, pyp), (pxp + dx * 12, pyp + dy * 12), 2)
    pygame.draw.circle(surf, (80, 255, 120), (int(pxp), int(pyp)), 3)
    screen.blit(surf, (10, 10))


# ----------------------------------------------------------------- main
def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Facility Raycaster 2.5D")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("consolas,menlo,monospace", 18)
    big = pygame.font.SysFont("consolas,menlo,monospace", 40, bold=True)

    pygame.event.set_grab(True)
    pygame.mouse.set_visible(False)
    pygame.mouse.get_rel()

    assets = build_assets()
    minimap = build_minimap()
    player = Player(*SPAWN)
    orbs = place_orbs(assets["orb_sprites"])
    total = len(orbs)
    zbuf = [MAX_DIST] * NUM_RAYS
    show_map = True
    t = 0.0

    while True:
        dt = min(clock.tick(FPS) / 1000.0, 0.05)
        t += dt

        for e in pygame.event.get():
            if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE):
                pygame.quit()
                sys.exit()
            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_TAB:
                    show_map = not show_map
                elif e.key == pygame.K_e:
                    toggle_doors(player)

        mouse_dx, _ = pygame.mouse.get_rel()
        player.update(dt, pygame.key.get_pressed(), mouse_dx)
        update_doors(dt, player)

        pf = FH[int(player.y) * MAP_W + int(player.x)]
        for o in orbs:
            if (not o.collected and abs(o.floor - pf) < 0.3
                    and math.hypot(o.x - player.x, o.y - player.y) < 0.5):
                o.collected = True

        draw_background(screen, assets, player.angle)
        cast_world(screen, player, assets, zbuf)
        draw_sprites(screen, player, orbs, zbuf, t)

        if show_map:
            draw_minimap(screen, minimap, player, orbs)

        collected = sum(o.collected for o in orbs)
        hud = font.render(f"FPS {clock.get_fps():4.0f}   Orbs {collected}/{total}", True, (255, 255, 255))
        screen.blit(hud, (WIDTH - hud.get_width() - 12, 10))
        pygame.draw.circle(screen, (255, 255, 255), (WIDTH // 2, HEIGHT // 2), 2)

        near = doors_in_front(player)
        if near:
            word = "close" if DOOR_T[near[0][1]] else "open"
            msg = font.render(f"[E] {word} door", True, (255, 230, 140))
            screen.blit(msg, msg.get_rect(center=(WIDTH // 2, HEIGHT - 50)))

        if collected == total:
            msg = big.render("ALL ORBS COLLECTED!", True, (255, 230, 120))
            screen.blit(msg, msg.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 80)))

        pygame.display.flip()


if __name__ == "__main__":
    main()
