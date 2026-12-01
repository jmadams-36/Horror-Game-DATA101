# Facility Raycaster ECS Restructure Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn the single-file raycaster into a modular ECS package with chunked JSON levels that renders frame-for-frame identically to the original.

**Architecture:** A small custom ECS (registry + spatial grid) holds the player, doors and orbs; systems own behaviour; the existing column ray loop runs unchanged on an `ActiveWindow` of flat typed arrays stitched from the 3x3 chunks around the player. Everything receives its collaborators through constructors; an event bus decouples systems.

**Tech Stack:** Python 3, pygame (pygame-ce works too), pytest for tests only.

**Spec:** `docs/superpowers/specs/2026-11-16-ecs-restructure-design.md`

## Global Constraints

- Runtime dependency: pygame only. pytest is development-only.
- `raycaster_game_facility.py` is not modified.
- Output must match the original pixel for pixel on a scripted run; frame time must not regress.
- Ray-loop float math stays in world coordinates; only the integer tile index is window-relative (keeps floats bit-identical).
- Floor heights are stored as doubles (`array('d')`), never single floats.
- Random-number call order is preserved: `random.seed(7)` then textures in legend order, then orb phases from the global generator; orb placement uses `random.Random(5)`; sky uses `random.Random(11)`.
- Defaults: chunk size 32, window 3x3 chunks.
- No module-level mutable game state.

## Review Focus

1. A level file uses a tile character missing from the legend: loader raises `LevelError` naming the character and its position (Task 3).
2. A chunk file is missing or has ragged rows: missing chunk inside the level raises `LevelError`; ragged rows raise `LevelError` naming the row (Task 3).
3. The spawn point is inside a wall: loader raises `LevelError` (Task 3).
4. The level border is not solid: loader raises `LevelError` (the ray loop depends on it) (Task 3).
5. The player crosses a chunk border while a door is half open: door state and position on screen are unchanged after the window rebuild (Task 5).

---

### Task 1: Scaffold, config, events, reference capture

**Files:** Create `facility/__init__.py`, `facility/config.py`, `facility/events.py`, `tests/conftest.py`, `tests/golden/capture_original.py`, `tests/test_events.py`

**Interfaces — Produces:**
- `config.DisplayConfig(width=960, height=600, fps=60, scale=2, fov_deg=66.0)` with properties `half`, `num_rays`, `plane_len`
- `config.MovementConfig(move_speed=3.0, sprint_mult=1.7, rot_speed=2.2, mouse_sens=0.0025, radius=0.2)`
- `config.WorldConfig(eye_h=0.5, ceil_h=1.4, door_h=0.95, max_step=0.12, door_speed=1.6)`
- `config.RenderConfig(tex_size=64, shade_levels=16, max_dist=16.0)`
- `config.GameConfig(display, movement, world, render)` — all frozen dataclasses
- `events.EventBus.subscribe(event_type, handler)`, `.publish(event)`; event dataclasses `DoorToggled(entity, target)`, `PickupCollected(entity)`, `AllPickupsCollected()`, `ChunkChanged(cx, cy)`
- `capture_original.run(script) -> list[bytes]`: runs the original module headless with patched clock (16 ms ticks, 60 fps reading), scripted keys/mouse/events, returning raw RGB bytes per frame
- A script is a list of per-frame dicts: `{"keys": set of pygame key constants, "mouse_dx": int, "down": list of key constants}`

- [ ] Test: bus delivers an event only to subscribers of its type, in subscription order
- [ ] Implement, run `pytest tests/test_events.py`, expect pass
- [ ] Write `capture_original.py`, run it for 5 frames, expect 5 frames of 960*600*3 bytes

### Task 2: ECS core

**Files:** Create `facility/ecs/__init__.py`, `registry.py`, `spatial.py`, `system.py`; Test `tests/test_registry.py`, `tests/test_spatial.py`

**Interfaces — Produces:**
- `Registry.create(*components) -> int`, `.add(e, component)`, `.get(e, T) -> T` (KeyError if absent), `.try_get(e, T) -> T | None`, `.has(e, T) -> bool`, `.remove(e, T)`, `.destroy(e)`, `.alive(e)`, `.query(*types) -> list[tuple]` of `(e, c1, c2, ...)` in ascending entity order, cached until any involved store changes
- `Registry.on_change(T, added, removed)` callbacks `(e, component)`
- `SpatialGrid(cell=4.0)`: `.insert(e, x, y)`, `.move(e, x, y)`, `.remove(e)`, `.in_rect(x0, y0, x1, y1) -> list[int]` (ascending), `.in_radius(x, y, r) -> list[int]` (exact distance filter, ascending)
- `System` protocol: `update(dt: float) -> None`

- [ ] Tests: create/get/remove/destroy; query returns only entities having all types; query result reflects later add and destroy; destroyed ids are not reused; grid radius query excludes an entity at distance r+0.01 and finds one across a cell border; move updates membership
- [ ] Implement, run, expect pass

### Task 3: Tiles, level, loader, level data

**Files:** Create `facility/world/__init__.py`, `tiles.py`, `level.py`, `loader.py`, `tools/level_tool.py`, `levels/facility/level.json`, `levels/facility/chunks/*.json`; Test `tests/test_loader.py`, `tests/test_level_tool.py`

**Interfaces — Produces:**
- `tiles.KIND_OPEN = 0`, `KIND_WALL = 1`, `KIND_DOOR = 2`
- `tiles.TileDef(char, kind, wall_tex, floor_id, height, roof, state, spawnable, map_color)`
- `tiles.TileRegistry.from_legend(legend, texture_ids, floor_ids)`; `.by_char(ch)`, `.by_index(i)`, `.index_of(ch)`
- `level.Chunk` with typed arrays `kind('b')`, `wall_tex('B')`, `floor_id('B')`, `height('d')`, `roof('B')`, `state('H')`, `tile('B')`, each `size*size`, padded solid outside the level
- `level.Level`: `.width`, `.height`, `.chunk_size`, `.tiles`, `.spawn (x, y, angle)`, `.zones`, `.theme`, `.chunk(cx, cy) -> Chunk | None` (lazy, LRU-cached), `.tile_at(x, y) -> TileDef` (solid filler outside)
- `loader.load_level(path) -> Level`; `loader.LevelError`
- `level.json` keys: `size`, `chunk_size`, `spawn {x, y, angle_deg}`, `textures` (ordered name -> `{generator, args}`), `floors` (name -> rgb or null for backdrop grass), `roles {riser, door, lintel, edge}`, `roof_color`, `legend`, `pickup_zones [{rect, count}]`
- `tools/level_tool.py split <grid.txt> <level_dir>` and `join <level_dir> <grid.txt>`

- [ ] Tests: loading `levels/facility` gives 40x30, spawn `(20.0, 27.0, -pi/2)`, `tile_at(8,5)` is a wall with the metal texture, `tile_at(15,6)` has height 0.4 and roof, `tile_at(14,10)` is a door; outside the level is solid; split then join round-trips the original grid; the five Review Focus errors each raise `LevelError`
- [ ] Implement; generate level data from the original `LEVEL` with the tool; run, expect pass

### Task 4: Active window and world queries

**Files:** Create `facility/world/window.py`, `queries.py`; Test `tests/test_window.py`, `tests/test_queries.py`

**Interfaces — Produces:**
- `ActiveWindow(level, radius=1)`: `.ox`, `.oy` (world tile origin), `.w`, `.h`, arrays `.kind`, `.wall_tex`, `.floor_id`, `.height`, `.roof`, `.state`, `.door_open('d')`; `.center_on(x, y) -> bool` (True when rebuilt); `.index(tx, ty) -> int`; `.contains(tx, ty)`; `.chunks() -> list[(cx, cy)]`; outer ring forced solid with the `edge` texture
- `WorldQueries(level, window, world_cfg)`: `.floor_height(x, y)`, `.blocked(x, y, from_x, from_y, radius) -> bool`, `.reachable_tiles(tx, ty) -> set[(int, int)]`, `.line_of_sight(x0, y0, x1, y1) -> bool`

- [ ] Tests: every in-level tile of the window equals the original flat arrays (kind, texture, height, roof) for windows centred in chunk (0,0) and (1,0); `center_on` returns False inside the same chunk; ring is solid; `blocked` matches the original `Player.blocked` on a 0.25-tile sample grid with doors shut; reachable set equals the original's; line of sight is False through a wall and True along the lobby
- [ ] Implement, run, expect pass

### Task 5: Components and gameplay systems

**Files:** Create `facility/ecs/components.py`, `facility/input.py`, `facility/systems/__init__.py`, `player_control.py`, `movement.py`, `doors.py`, `interaction.py`, `pickups.py`, `spawning.py`, `streaming.py`; Test `tests/test_systems.py`

**Interfaces — Produces:**
- Components: `Position(x, y, z=0.0)`, `Facing(angle)`, `Body(radius)`, `Eye(height)`, `PlayerControl()`, `MoveIntent(dx, dy)`, `Sprite(surface, scale=0.4, z_offset=0.24)`, `Hover(phase, amp=0.04, speed=2.5)`, `Pickup(reach=0.5, z_tolerance=0.3)`, `Door(tx, ty, open=0.0, target=0)`, `Interactable(kind, reach=1.8)`
- `input.InputState(forward, back, strafe_left, strafe_right, turn_left, turn_right, sprint, mouse_dx, interact, toggle_map, quit)`; `InputSource` protocol `poll() -> InputState`; `PygameInput`
- `PlayerControlSystem(registry, input_state_provider, movement_cfg)`, `MovementSystem(registry, spatial, queries, world_cfg)`, `StreamingSystem(registry, window, level, bus, populate)`, `DoorSystem(registry, window, bus, world_cfg, player)`, `InteractionSystem(registry, spatial, player)` with `.register(kind, handler)`, `.trigger()`, `.prompt() -> str | None`, `PickupSystem(registry, spatial, bus, player)`, `Progress(bus)` with `.total`, `.collected`, `.complete`
- `spawning.spawn_player(registry, level, queries, world_cfg) -> int`, `spawn_doors_for_chunk(registry, level, cx, cy)`, `spawn_pickups(registry, level, queries, sprites) -> int`
- Handler protocol: `prompt(actor, target) -> str`, `interact(actor, target, in_reach: list[int])`

- [ ] Tests: holding forward for 60 frames from spawn moves the player to the same position as the original (tolerance 0); the player cannot pass a shut door and can pass after it opens; E toggles both leaves of the double entrance door; a door never closes on the tile the player stands in; pickup within 0.5 and same floor is collected and publishes `PickupCollected`; orb positions equal the original's; crossing x=32 with a half-open door keeps its `open` value and writes it into the rebuilt window
- [ ] Implement, run, expect pass

### Task 6: Rendering

**Files:** Create `facility/render/__init__.py`, `lighting.py`, `textures.py`, `backdrop.py`, `raycaster.py`, `sprites.py`

**Interfaces — Produces:**
- `lighting.DistanceFog(shade_levels, max_dist)`: `.level_scale`, `.texture_factor(level, side)`, `.strip_factor(t)`, `.sprite_factor(depth)`
- `textures.register(name)` decorator for generators `(tex_size, **args) -> Surface`; `TextureLibrary(theme, render_cfg, lighting)`: `.ids` (name -> id), `.shaded[id][side][level]`, `.role(name) -> id`; `make_orb(color)`
- `backdrop.Backdrop(display, world, render, lighting, floors, roof_color)`: `.draw(screen, angle)`, `.floor_strips`, `.roof_strip`
- `raycaster.Camera(x, y, eye, dir_x, dir_y, plane_x, plane_y)`; `Raycaster(display, world, render, lighting, textures, backdrop, window)`: `.render(screen, camera, zbuf)`
- `sprites.SpriteRenderer(display, lighting, registry, spatial, window)`: `.render(screen, camera, zbuf, t)`

- [ ] Port the loop keeping constants in locals and closures; covered by the golden test in Task 8

### Task 7: UI, game loop, launcher

**Files:** Create `facility/ui/__init__.py`, `hud.py`, `minimap.py`, `facility/audio.py`, `facility/game.py`, `main.py`

**Interfaces — Produces:**
- `Hud(display, progress, interaction)`: `.draw(screen, fps)`
- `Minimap(level, window, registry, bus, cell=5)`: `.draw(screen, camera)`
- `audio.AudioService` protocol `play(name, x=None, y=None)`; `NullAudio`
- `Game(config, level_path, input_source=None, clock=None, on_frame=None)`: `.run()`, `.step() -> bool`

- [ ] Implement; `python main.py` under the dummy video driver runs 10 frames without error

### Task 8: Golden comparison and timing

**Files:** Create `tests/test_golden.py`, `tests/golden/bench.py`

- [ ] Test: a 900-frame script (walk to the entrance, open the doors, climb the stairs, cross to chunk (1,0), collect orbs, toggle the map, mouse turns) yields zero differing frames between `capture_original.run` and the new `Game`
- [ ] Run `bench.py`: mean frame time of the new game is no worse than the original's (within 5%)

### Task 9: Extension slots

**Files:** Create `facility/ecs/slots.py`, `docs/next-step-npc-monster-questions.md`; Test `tests/test_slots.py`

**Interfaces — Produces:** `Npc(name)`, `TaskAssignment(task_id, target, status="idle")`, `Dialogue(lines: dict[str, list[str]])` with `.lines_for(state)`, `Disguise(appears_as, tells: list[str])`, `Weapon(kind, ammo)`, `Health(current, maximum)`, `AlwaysActive()`

- [ ] Tests: each slot attaches and queries; `Dialogue.lines_for` falls back to `"default"`; an entity gaining `Disguise` appears in `query(Npc, Disguise)`
- [ ] Implement, run the full suite, expect pass

### Task 10: Deliver

- [ ] Copy the tree into `C:\Users\prcgr\Raycaster Facility`, add `README.md` (run, test, layout, how to add a tile, level, system)
