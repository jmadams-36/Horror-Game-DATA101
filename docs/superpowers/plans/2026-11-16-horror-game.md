# Facility Horror Game Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn the walkable facility into the game in the spec: a dark building, three NPCs sent on timed jobs, an imposter at the office door, machines, a roaming monster, and an exit that opens after 21 tasks.

**Architecture:** Every rule is a new system added to the existing `Simulation` by one function, `install_gameplay`, which runs only when the level lists `entities`. Systems talk through the event bus and are driven headless in tests; drawing (text box, bars, panels, dark lighting) lives in `ui/` and `render/` and only reads state. The old `levels/facility` has no `entities`, so it keeps its orbs, fog and pixel-identical frames.

**Tech Stack:** Python 3.14, pygame (or pygame-ce), pytest for tests only.

**Spec:** `docs/superpowers/specs/2026-11-16-horror-game-design.md`

## Global Constraints

- Runtime dependency: pygame only. No existing system is rewritten; existing files get additive changes only.
- `tests/test_golden.py` and every existing test pass after every task. `levels/facility` and `raycaster_game_facility.py` are not modified.
- Every timing and chance lives in `GameplayConfig`; no rule number is written in a system.
- Systems never import pygame. Art reaches the simulation through a `sprite_for(key: str)` callable (tests use `str`).
- All randomness in rules comes from the `random.Random` handed to `install_gameplay`. Tests force outcomes by setting a chance to 0.0 or 1.0 with `dataclasses.replace`.
- The new level is at most 2x2 chunks (64x48, chunk 32) so the whole map is always inside the active window; the monster relies on this to move and see anywhere.
- The game never pauses: timers run while a text box is open.
- On-screen text stands in for sound: systems publish `Notice(text)`.
- Run tests with `python -m pytest -q`. Commit steps apply only if the folder is a git repository.

## Decisions this plan adds to the spec (flag to David)

- The door conversation has five options (three questions, let in, send away), so number keys 1-5 pick, not 1-4.
- A knock does not open the text box by itself: it shows a notice, and E on the office door answers it. The office door cannot be opened while someone is at it.
- The view has no vertical look, so the three shot spots are spread left to right.
- When roaming, the monster wears the body of the NPC it last imitated (Mara before any); the creature above it shows only in the beam.
- The minimap is disabled on gameplay levels (it would show the monster).
- NPC names and their five task names each are in `level.json`.
- Replacement is rolled when a returning NPC reaches the door, not when its timer ends.

## Review Focus

1. NPC due while the player is outside or the office door is open: no knock, nothing lost; the knock comes once the player is inside with the door shut (Task 7).
2. `level.json` `entities` is malformed (unknown type, not exactly 3 NPCs, an NPC without 5 tasks, a spot inside a wall, no office or exit, fewer than 2 waypoints): `LevelError` naming the problem (Task 1).
3. Player walks away mid-conversation or mid-machine attempt, or presses a choice key with no box open or an index past the last option: the box or attempt closes quietly, the key is ignored, no noise, no penalty (Tasks 5, 8).
4. The monster has no route to its goal (doors shut around it or its target): it keeps patrolling, no exception, no stall (Task 12).
5. Shots fired with no attack running, or after the 6th round: ignored; restart with R from any state gives a fresh game with the cursor captured and the light off (Tasks 4, 11).

---

## Milestone 1: map, darkness, flashlight, office, locked exit

### Task 1: Config, events, level placements

**Files:** Modify `facility/config.py`, `facility/events.py`, `facility/world/level.py`, `facility/world/loader.py`. Create `facility/world/placements.py`, `tests/test_placements.py`.

**Interfaces — Produces:**
- `config.GameplayConfig` (frozen), reachable as `GameConfig().gameplay`:
  `npc_task_seconds=45.0, frightened_line_chance=0.33, replace_base=0.10, replace_per_task=0.05, replace_cap=0.50, held_back_spacing=10.0, knock_gap=2.0, knock_repeat=8.0, attack_seconds=5.0, attack_seconds_lost_per_entry=1.0, attack_min_seconds=2.0, attack_rounds=6, attack_spots=3, attack_spot_spread=0.35, attack_hit_radius=0.09, machine_hits=3, machine_sweep_seconds=0.9, machine_zone=0.2, dark_view_tiles=2.0, light_range_tiles=10.0, light_cone_deg=40.0, monster_patrol_mult=0.5, monster_chase_speed=4.0, monster_sight_tiles=10.0, monster_catch_radius=0.6, npc_walk_speed=2.5, npc_leave_timeout=6.0, talk_reach=2.5, typewriter_cps=40.0, notice_seconds=4.0`
- Events (frozen dataclasses): `Notice(text: str)`, `TaskCompleted(task_id: str)`, `AllTasksCompleted()`, `NpcSent(npc: int, task_id: str)`, `NpcDied(npc: int)`, `NoiseMade(x: float, y: float)`, `ImposterArrived()`, `ImposterDismissed(how: str)` (`"sent_away"` or `"repelled"`), `GameWon()`, `GameLost(reason: str)`.
- `Level.entities: list[dict]` (default `[]`) and `Level.lighting: str` (`"fog"` default, or `"dark"`), read from `level.json` keys `entities` and `lighting`.
- `placements.Placements` (frozen): `npcs: tuple[NpcSpot, ...]` (`NpcSpot(name, x, y, tasks: tuple[str, ...])`), `machines: tuple[MachineSpot, ...]` (`MachineSpot(id, x, y)`), `checklist: tuple[float, float]`, `office_rect: tuple[int, int, int, int]` (inclusive tiles), `office_door: tuple[int, int]`, `exit_door: tuple[int, int]`, `exit_rect: tuple[int, int, int, int]`, `waypoints: tuple[tuple[float, float], ...]`; `in_office(x, y) -> bool`, `in_exit(x, y) -> bool`.
- `placements.read_placements(level: Level) -> Placements`, raising `LevelError`.

Entity shapes in `level.json`: `{"type":"npc","name":..,"x":..,"y":..,"tasks":[5 names]}`, `{"type":"machine","id":..,"x":..,"y":..}`, `{"type":"checklist","x":..,"y":..}`, `{"type":"office","rect":[x0,y0,x1,y1],"door":[tx,ty]}`, `{"type":"exit","door":[tx,ty],"rect":[x0,y0,x1,y1]}`, `{"type":"waypoint","x":..,"y":..}`.

- [ ] **Step 1: Write failing tests** in `tests/test_placements.py`, building levels in `tmp_path` from a 6-row grid:
  - `test_defaults`: `GameConfig().gameplay.npc_task_seconds == 45.0`, `.replace_cap == 0.5`, `.attack_rounds == 6`; the old level loads with `entities == []` and `lighting == "fog"`.
  - `test_reads_all_placements`: a valid list gives 3 npcs with 5 tasks each, the machine ids in file order, `in_office` true inside the rect and false on the door tile.
  - `test_rejects_bad_entities`, parametrised over Review Focus 2's six cases plus "office door tile is not a door" and "5 machines required"; each asserts `pytest.raises(LevelError, match=<the offending type or name>)`.
- [ ] **Step 2:** Run `python -m pytest tests/test_placements.py -q`; expect import failures.
- [ ] **Step 3:** Implement. `read_placements` requires exactly 3 npcs, 5 machines, 1 checklist, 1 office, 1 exit, at least 2 waypoints; point entities must be on open floor; both `door` tiles must be door tiles.
- [ ] **Step 4:** Run the whole suite; expect all green.
- [ ] **Step 5:** Commit `feat: gameplay config, events and level placements`.

### Task 2: The station level

**Files:** Create `levels/station/level.json`, `levels/station/chunks/*.json` (via `tools/level_tool.py split`), `levels/station/grid.txt`, `tests/test_station_level.py`. Modify `main.py` (load `levels/station`; update the controls docstring).

**Interfaces — Produces:** a level whose `read_placements` succeeds, with `"lighting": "dark"`, size `[64, 48]`, spawn `(5.0, 22.5)` facing east, no `pickup_zones`.

Layout (inclusive tile rects of floor; everything else wall; every floor tile roofed; legend `1` concrete wall, `2` metal wall for machine rooms, `.` concrete floor, `o` carpet floor for the office, `D` door):

| Area | Floor rect (x0,y0,x1,y1) | Door tile |
|---|---|---|
| North hall | 8,8,55,9 | |
| South hall | 8,38,55,39 | |
| West hall | 8,8,9,39 | |
| East hall | 54,8,55,39 | |
| Cross corridors | 24,10,25,37 and 40,10,41,37 | |
| Office | 2,20,6,27 | 7,24 |
| Machine rooms m1..m5 | 2,6,6,11 / 2,36,6,41 / 57,6,61,11 / 57,36,61,41 / 30,41,35,45 | 7,9 / 7,38 / 56,9 / 56,38 / 32,40 |
| Inventory | 30,2,35,6 | 32,7 |
| Exit vestibule | 57,23,60,25 | 56,24 |

Entities: NPCs Mara (3.0, 21.5), Tobin (3.0, 24.5), Elise (3.0, 26.5). Tasks — Mara: Reset breaker C, Drain pump 2, Swap filter 4, Log boiler pressure, Reseat coolant valve. Tobin: Patch conduit 7, Restart server rack B, Clear vent 3, Refill generator, Test alarm panel. Elise: Seal hatch 12, Calibrate sensor 5, Replace fuse bank A, Bleed steam line, Lock records cage. Machines m1 (3.5, 8.5), m2 (3.5, 38.5), m3 (60.5, 8.5), m4 (60.5, 38.5), m5 (33.0, 44.5). Checklist (33.0, 3.5). Office rect `[2,20,6,27]` door `[7,24]`. Exit door `[56,24]` rect `[57,23,60,25]`. Waypoints (9,9) (25,9) (41,9) (55,9) (55,39) (41,39) (25,39) (9,39) (25,24) (41,24).

- [ ] **Step 1: Write failing tests:** `test_loads_and_places` (`load_level` + `read_placements` succeed; 3/5/1 counts; 15 distinct task names); `test_everything_is_reachable` (`reachable_tiles` from spawn contains every NPC, machine, checklist and waypoint tile and a tile of `exit_rect`); `test_two_ways_round` (with tile (24,20) and (25,20) treated as walls, a flood fill from (9,9) still reaches (55,39)); `test_fits_one_window` (`chunks_wide <= 2 and chunks_high <= 2`).
- [ ] **Step 2:** Run; expect "no level.json".
- [ ] **Step 3:** Write `grid.txt` from the table (a short throwaway script is fine; do not keep it), write `level.json` (textures: `stone` concrete, `metal`, `door` shutter, `riser`; roles riser/door/lintel/edge filled; dark `roof_color`), run `python tools/level_tool.py split levels/station/grid.txt levels/station`.
- [ ] **Step 4:** Run the suite; all green. Point `main.py` at `levels/station`.
- [ ] **Step 5:** Commit `feat: station level`.

### Task 3: Darkness and flashlight

**Files:** Modify `facility/render/lighting.py`, `facility/render/backdrop.py`, `facility/render/raycaster.py`, `facility/render/sprites.py`, `facility/ecs/components.py`, `facility/input.py`, `facility/game.py`. Create `facility/systems/light.py`, `tests/test_lighting.py`.

**Interfaces — Produces:**
- `InputState.flashlight: bool` (F pressed this frame).
- `systems.light.LightState(on: bool = False, ambient: bool = False)` and `LightSystem(registry, player, placements, get_input, light)`; `update` toggles `on` on `flashlight` and sets `ambient = placements.in_office(player)`.
- `lighting.Band(level_scale: float, max_dist: float)`; `lighting.Flashlight(shade_levels, gameplay: GameplayConfig, plane_len: float)` with the `DistanceFog` methods plus `on`, `ambient`, `bands: tuple[Band, Band]` (0 dark = `dark_view_tiles`, 1 lit = `light_range_tiles`), `column_bands(num_rays) -> bytes | None` (one 0/1 per ray: all 1 when `ambient`; when `on`, 1 where `abs(cam_x) <= tan(cone/2) / plane_len`; else all 0), `in_beam(ray: int, depth: float) -> bool` (false when off; ignores `ambient`), `sprite_factor(depth, ray=None)`. Its `texture_factor` reaches 0.0 at the last level. `DistanceFog.bands = None` and `DistanceFog.column_bands()` returns `None`.
- `Backdrop.band_strips: list[tuple[floor_strips, roof_strip]] | None`, one per band; with `Flashlight` the sky and ground are plain black.
- `components.BeamOnly()` marker: `SpriteRenderer` skips the sprite unless `lighting.in_beam(centre_ray, depth)`.
- `Game` builds `Flashlight` when `level.lighting == "dark"` and copies `sim.gameplay.light.on/ambient` into it each frame.

Ray loop change: once per frame `cols = lighting.column_bands(NUM_RAYS)`; inside `for i`, `if cols is not None:` pick `LVL_SCALE`, `floors`, `roof` from band `cols[i]`. The `None` path must execute exactly the current statements.

- [ ] **Step 1: Write failing tests:** `test_cone_columns` (off: all 0; on: centre ray 1, ray 0 is 0, the count of 1s equals the count of rays with `abs(cam_x) <= tan(radians(20)) / plane_len`; ambient: all 1); `test_ranges` (`bands[0].max_dist == 2.0`, `bands[1].max_dist == 10.0`, `texture_factor(shade_levels - 1, 0) == 0.0`); `test_in_beam` (on, centre ray, depth 9.9 true; depth 10.1 false; off false; ambient-only false); `test_fog_has_no_bands`; `test_f_toggles` (two `flashlight=True` steps turn `LightState.on` on then off; `ambient` is true at spawn); `test_dark_frame_differs_from_lit` (render one frame of `levels/station` with the light off and one with it on; the frames differ, and with the light off a pixel at the centre of a wall 6 tiles ahead is black).
- [ ] **Step 2:** Run; expect failures.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run the suite. `tests/test_golden.py` must pass unchanged.
- [ ] **Step 5:** Commit `feat: darkness and flashlight`.

### Task 4: Gameplay wiring, objectives, locked exit, restart

**Files:** Create `facility/gameplay.py`, `facility/systems/objectives.py`, `tests/test_objectives.py`. Modify `facility/simulation.py`, `facility/ecs/components.py`, `facility/systems/doors.py`, `facility/ui/hud.py`, `facility/input.py`, `facility/game.py`.

**Interfaces — Produces:**
- `Simulation(config, level, pickup_sprites, rng, bus=None, sprite_for=str, gameplay_rng=None)`; `sim.gameplay: Gameplay | None` (None when `level.entities` is empty). While `sim.gameplay.objectives.state != "playing"`, `Simulation.step` updates nothing.
- `gameplay.Gameplay` dataclass, filled in by later tasks: `placements, light, objectives, board, notices, dialogue, npcs, door, machines, attack, monster` (unset ones `None`). `install_gameplay(sim, sprite_for, rng) -> Gameplay` builds them and adds the systems.
- `components.Locked(reason: str)`: `DoorSystem.interact` leaves locked doors alone and `prompt` returns the reason.
- `objectives.TaskBoard(bus, npc_tasks: dict[int, list[str]], machine_ids: list[str])`: `total` (21 on the station), `done: set[str]`, `remaining(npc) -> list[str]`, `away: dict[int, str]`, `complete(task_id)` (publishes `TaskCompleted`, then `AllTasksCompleted` once), `npc_tasks_done -> int`, `left -> int`, `reassign(dead: int, living: list[int])` (each task in turn to the living NPC with the fewest remaining, ties to the lower id). Machine task ids are `"machine:<id>"`; the checklist is `"inventory"`. Until Task 6 the board is built with placeholder NPC ids 1..3.
- `objectives.Objectives(bus, registry, player, placements, board)`: `state` in `"playing" | "won" | "lost"`, `reason: str`; locks the exit door with `Locked("Exit locked")`, unlocks on `AllTasksCompleted` and publishes `Notice("The exit is unlocked.")`; `update` publishes `GameWon` when the player is in `exit_rect`; `GameLost` sets `lost` and the reason.
- `objectives.Notices(bus, seconds)`: `current() -> list[str]`, aged by `update(dt)`.
- `InputState.restart: bool` (R pressed). `Game.restart()` rebuilds the `Simulation`; R calls it only when the state is not `playing`.
- `Hud`: orb counter and banner only when `progress.total > 0`; otherwise `Tasks <done>/<total>`, notices, and a centred `YOU GOT OUT` or `<reason>` with `R to restart`. Minimap is not drawn when `sim.gameplay` exists.

- [ ] **Step 1: Write failing tests** with a `station` fixture in `tests/conftest.py` (`Simulation(GameConfig(), load_level(root / "levels" / "station"), [], random.Random(7), gameplay_rng=random.Random(1))`) and a helper `run(sim, seconds, **inputs)` stepping at 1/60:
  - `test_old_level_has_no_gameplay`; `test_board_counts` (`total == 21`, `left == 21`).
  - `test_exit_is_locked_then_opens` (exit door has `Locked`; after completing all 21 ids it does not, and exactly one `AllTasksCompleted` and one unlock notice were published).
  - `test_locked_exit_blocks_walking` (300 forward steps from (55.5, 24.5) facing east, with E pressed every 10th step, leave `x < 56` and state `playing`).
  - `test_walking_into_the_exit_wins` (all 21 ids completed, E at the exit door, walk east: state `won`, one `GameWon`).
  - `test_frozen_after_loss` (publish `GameLost("x")`: state `lost`, reason `"x"`, and the player's position is unchanged after 60 forward steps).
  - `test_reassign` (dead NPC with 3 tasks left; living A, the lower id, has 2 and B has 4: A ends with 5 and B with 4, A's list being its own 2 followed by the dead NPC's 3 in order).
  - `test_restart_gives_a_fresh_game` (in `tests/test_window.py` style with a scripted input: lose, press R; `game.sim` is a new object, state `playing`, light off).
- [ ] **Step 2:** Run; expect failures.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run the suite; golden still green. Manual check: `python main.py` starts in a lit office, halls are black, F shows a cone, the east door says "Exit locked".
- [ ] **Step 5:** Commit `feat: objectives, locked exit, restart`.

---

## Milestone 2: text box, sending NPCs, returns, winning

### Task 5: Dialogue system and text box

**Files:** Create `facility/systems/dialogue.py`, `facility/ui/textbox.py`, `tests/test_dialogue.py`. Modify `facility/input.py`, `facility/game.py`, `facility/gameplay.py`.

**Interfaces — Produces:**
- `dialogue.DialogueBox(speaker: str, portrait: str, text: str, options: list[str], on_choice: Callable[[int], None], anchor: tuple[float, float] | None = None)`.
- `dialogue.DialogueSystem(registry, player, get_input, cfg)`: `current: DialogueBox | None`, `shown: str` (typewriter at `typewriter_cps`), `open(box)`, `close()`, `say(text)` (replace text, keep options, restart typewriter), `choose(index)` (ignored when no box or out of range; otherwise calls `on_choice`). `update` applies `InputState.choice` and closes a box whose `anchor` is farther than `talk_reach` from the player.
- `InputState.choice: int | None` (number keys 1-5 give 0-4), `InputState.click: tuple[int, int] | None`, `InputState.fire: bool` (left button pressed).
- `ui.textbox.TextBox(display)`: `draw(screen, dialogue, portrait_for)`, `option_at(pos) -> int | None`. `Game`: while a box with options is open, release the cursor (`input.set_captured(False)` if the source has it), zero `mouse_dx`, turn a click into `choice` via `option_at`, and clear `fire`; recapture when it closes.

- [ ] **Step 1: Write failing tests:** `test_typewriter` (40 cps: after 0.5 s `shown` is the first 20 characters; never longer than the text); `test_choice_calls_back_once` (choice 1 calls `on_choice(1)`); `test_bad_choices_are_ignored` (choice with no box; index 9 with 2 options: no call, no exception); `test_walking_away_closes` (anchor 3 tiles away: closed after one update); `test_game_keeps_running` (a box open for 1 s of steps advances `sim.time` by 1 s); `test_number_keys_map` (`state_from_pygame` with `K_1`..`K_5` gives 0..4); `test_option_at` (the centre of each drawn option rect returns its index; a point above the box returns None).
- [ ] **Step 2:** Run; expect failures. **Step 3:** Implement. **Step 4:** Suite green.
- [ ] **Step 5:** Commit `feat: dialogue system and text box`.

### Task 6: NPCs, sending, the 45-second trip

**Files:** Create `facility/systems/npc_tasks.py`, `facility/world/pathfinding.py`, `facility/render/actors.py`, `tests/test_npc_tasks.py`, `tests/test_pathfinding.py`. Modify `facility/gameplay.py`, `facility/game.py`.

**Interfaces — Produces:**
- `pathfinding.find_path(start: tuple[int, int], goal: tuple[int, int], passable: Callable[[int, int], bool]) -> list[tuple[int, int]] | None` (4-neighbour breadth-first; includes both ends; `None` when there is no route).
- `actors.ActorArt(rng)`: `sprite_for(key) -> Surface` and `portrait_for(key) -> Surface` for keys `"npc:<name>"`, `"creature"`, `"spot"`, `"machine"`, `"checklist"`; generated in code.
- NPC entities: `Position, Npc(name), Sprite(scale=0.9, z_offset=0.45), Interactable("npc", reach=2.5)`; the board is now keyed by these ids.
- `npc_tasks.NpcTaskSystem(registry, bus, board, placements, dialogue, door_control, cfg, sprite_for, on_return)`: handler for kind `"npc"`. `status(npc) -> "idle" | "leaving" | "away" | "waiting" | "dead"`; `send(npc)` (next task from `board.remaining`, publishes `NpcSent`, records `board.away`, starts the `npc_task_seconds` timer at once); `come_home(npc)` (back on its spot, `idle`); `send_back_out(npc)` (same task, new timer); `kill(npc)`. When a timer ends: status `waiting` and `on_return(npc, task_id)`.
- Talking: the box says `"What do you need?"` with `["Go do: <task>", "Never mind"]`, or `"That's everything on my list."` with `["OK"]` when nothing remains.
- Leaving: the office door is set to open, the NPC walks at `npc_walk_speed` to the door tile and then loses `Position` and `Sprite`; the door is set to close. If it has not arrived within `npc_leave_timeout` it vanishes anyway.

- [ ] **Step 1: Write failing tests:** `test_path_basics` (straight corridor path length; walled-off goal gives `None`; start == goal gives a one-tile path); `test_three_npcs_in_the_office`; `test_talk_offers_the_next_task` (E facing Mara opens a box whose first option is `"Go do: Reset breaker C"`); `test_send_makes_them_leave_and_vanish` (after choosing 0 and `run(sim, 7)`, Mara has no `Position`, status `away`, `board.away[mara] == "Reset breaker C"`); `test_trip_takes_45_seconds` (with a recording `on_return`: nothing at 44.9 s after sending, one call `(mara, "Reset breaker C")` by 45.1 s); `test_one_trip_at_a_time_per_npc` (`send` on an away NPC does nothing); `test_all_three_can_be_away`; `test_done_npc_has_nothing_to_offer`.
- [ ] **Step 2:** Run; expect failures. **Step 3:** Implement. **Step 4:** Suite green.
- [ ] **Step 5:** Commit `feat: NPCs and timed trips`.

### Task 7: The door (real NPCs only), clipboard, winning

**Files:** Create `facility/systems/door_encounter.py`, `facility/ui/clipboard.py`, `tests/test_door_encounter.py`. Modify `facility/gameplay.py`, `facility/input.py`, `facility/game.py`.

**Interfaces — Produces:**
- `door_encounter.Visitor(npc: int, name: str, task_id: str, imposter: bool = False, frightened: bool = False, tells: frozenset[str] = frozenset(), fake_name: str = "", fake_task: str = "", due: float = 0.0)`.
- `door_encounter.DoorEncounterSystem(registry, bus, board, placements, dialogue, npcs, player, cfg, rng)`: `arrive(npc, task_id)` (queues a visitor), `waiting: list[Visitor]`, `at_door: Visitor | None`, `ask(question) -> str` for `"who" | "task" | "again"`, `let_in()`, `send_away()`. `FRIGHTENED_LINE = "Let me in, there's something out here."`; normal greetings `"It's {name}. Job's done, open up."` and `"{name} here. All finished."`.
- A visitor steps to the door only when the queue head is due, nobody is at the door, the player is inside `office_rect`, and the office door's `open == 0.0`. Then: `Notice("Someone is knocking at the office door.")` (repeated every `knock_repeat`), and the office door's `Interactable.kind` becomes `"office_door"` (handled here; prompt `"[E] answer the door"`) until the visitor is resolved. Answering opens a box with the opening line and options `["Who is it?", "What were you doing?", "Say that again.", "Let them in", "Send them away"]`.
- Real answers: who `"It's {name}."`, task `"I was on: {task}."`, again repeats the last line spoken.
- Let in a real NPC: `board.complete(task_id)`, `npcs.come_home(npc)`. Send away a real NPC with a normal greeting: `npcs.send_back_out(npc)`. After a real visitor is resolved the next one is due `knock_gap` later.
- `InputState.clipboard: bool` (Q held); `ui.clipboard.Clipboard.draw(screen, board, npcs)` lists each NPC with status and current task, then the tasks left.

- [ ] **Step 1: Write failing tests** (config with `frightened_line_chance=0.0` unless stated):
  - `test_knock_after_trip` (send Mara, `run(sim, 46)`: `at_door.name == "Mara"`, one knock notice).
  - `test_no_knock_while_outside_or_door_open` (player moved to (20, 9): after 60 s `at_door is None` and `len(waiting) == 1`; back inside with the door open: still none; door shut: knock within `knock_gap + 0.1`).
  - `test_office_door_cannot_be_opened_during_a_knock` (E at the door opens the box, door `target` stays 0).
  - `test_answers` (`ask("who") == "It's Mara."`, `ask("task") == "I was on: Reset breaker C."`, `ask("again")` equals the previous answer).
  - `test_let_in_counts` (task in `board.done`, Mara idle on her spot, `at_door is None`, door kind back to `"door"`).
  - `test_send_away_normal_greeting` (not done; status `away`; a new knock about 45 s later).
  - `test_one_at_a_time` (three sent together: after the first is let in, the second knocks `knock_gap` later, not before).
  - `test_frightened_rate` (3000 seeded real visitors at the default chance: fraction between 0.30 and 0.36; at 1.0 the opening line is exactly `FRIGHTENED_LINE`).
  - `test_full_run_wins` (drive every NPC through 5 trips letting everyone in, complete the 6 other ids on the board directly, walk into the exit: state `won`).
- [ ] **Step 2:** Run; expect failures. **Step 3:** Implement. **Step 4:** Suite green; manual check of milestone 2 in the window.
- [ ] **Step 5:** Commit `feat: door conversations, clipboard, winning`.

---

## Milestone 3: machines and the inventory check

### Task 8: Machines and checklist

**Files:** Create `facility/systems/machines.py`, `facility/ui/machine_bar.py`, `tests/test_machines.py`. Modify `facility/gameplay.py`, `facility/game.py`.

**Interfaces — Produces:**
- Machine entities `Position, Sprite, Interactable("machine")`; checklist entity `Interactable("checklist")`.
- `machines.Attempt(machine: int, marker: float, direction: int, zone_start: float, hits: int)` with marker and zone in 0..1.
- `machines.MachineSystem(registry, bus, board, placements, player, cfg, rng)`: handler for both kinds; `attempt: Attempt | None`; `fixed(machine) -> bool`. E on an unfixed machine starts an attempt (marker 0, moving right, crossing the bar in `machine_sweep_seconds`, bouncing at the ends; zone of width `machine_zone` placed by `rng`). E during an attempt: inside the zone gives a hit and a new zone; `machine_hits` hits complete `"machine:<id>"`; outside ends the attempt and publishes `NoiseMade(machine x, y)` and `Notice("The machine shrieks.")`. Moving out of reach ends the attempt silently. E on the checklist completes `"inventory"`. Prompts: `"[E] fix machine"`, `"[E] press"`, `"Machine running"`, `"[E] check inventory"`, `"Inventory checked"`.
- `ui.machine_bar.MachineBar.draw(screen, attempt)`.

- [ ] **Step 1: Write failing tests** using a stub rng whose `uniform` returns a fixed zone start (0.4):
  - `test_three_hits_fix_it` (press whenever `zone_start <= marker <= zone_start + 0.2`: after 3 presses `"machine:m1"` is done, `attempt is None`, no `NoiseMade`).
  - `test_miss_makes_noise_and_allows_retry` (press at marker < 0.1: one `NoiseMade` at (3.5, 8.5), attempt gone, not done; E again starts a new attempt with `hits == 0`).
  - `test_marker_bounces` (after `1.5 * machine_sweep_seconds` the marker is at 0.5 moving left).
  - `test_walking_away_cancels_quietly` (no `NoiseMade`, no completion).
  - `test_fixed_machine_does_nothing`; `test_checklist_counts_once` (two presses, one `TaskCompleted("inventory")`).
- [ ] **Step 2:** Run; expect failures. **Step 3:** Implement. **Step 4:** Suite green.
- [ ] **Step 5:** Commit `feat: machines and inventory check`.

---

## Milestone 4: replacement, tells, send-away rules, the attack, losing

### Task 9: Imposter rules (pure logic)

**Files:** Create `facility/systems/imposter.py`, `tests/test_imposter.py`.

**Interfaces — Produces:**
- `replacement_chance(npc_tasks_done: int, cfg) -> float` = `min(replace_cap, replace_base + replace_per_task * done)`.
- `pick_tells(rng) -> frozenset[str]`: one or two of `"name"`, `"task"`, `"repeat"`, never three.
- `misspell(name, rng) -> str`: doubles one interior letter or swaps two adjacent interior letters; first letter kept; never equal to `name`.
- `wrong_task(task, all_tasks, rng) -> str`: a different name from the 15.
- `stutter(line, rng) -> str`: the line with one word repeated once.
- `make_imposter(real: Visitor, all_tasks, rng) -> Visitor` (`imposter=True`, `frightened=True`, tells picked, `fake_name` and `fake_task` fixed for the encounter).
- `answer(visitor, question, last_line, rng) -> str`: the real answers from Task 7, with `fake_name` when `"name"` is a tell and the question is who, `fake_task` when `"task"` is a tell and the question is task, and `stutter` applied to every answer when `"repeat"` is a tell. The opening line is never altered.

- [ ] **Step 1: Write failing tests:** `test_chance_table` (0 done 0.10; 3 done 0.25; 8 done 0.50; 15 done 0.50); `test_one_or_two_tells` (1000 seeded picks: sizes only {1, 2}, both sizes and all three tells occur); `test_misspell` (for Mara, Tobin, Elise over 200 seeds: differs, same first letter, length differs by at most 1); `test_wrong_task_is_wrong`; `test_stutter_adds_one_repeated_word`; `test_tells_show_only_on_their_question` (name-only imposter: who answer is not `"It's Mara."`, task answer is the true one; task-only: the reverse; repeat-only: both true answers with one doubled word); `test_real_answers_are_clean`.
- [ ] **Step 2:** Run; expect failures. **Step 3:** Implement; switch `DoorEncounterSystem.ask` to `imposter.answer`. **Step 4:** Suite green.
- [ ] **Step 5:** Commit `feat: imposter tells`.

### Task 10: Replacement at the door, held-back queue, deaths

**Files:** Modify `facility/systems/door_encounter.py`, `facility/systems/npc_tasks.py`, `facility/gameplay.py`. Create `tests/test_replacement.py`.

**Interfaces — Consumes:** Task 9 functions. **Produces:**
- `DoorEncounterSystem.posing: bool`, `monster_free: bool` (false from `ImposterArrived` until `ImposterDismissed`), `on_imposter_let_in: Callable[[Visitor], None]` (set by Task 11; until then it publishes `GameLost("You let it in.")`).
- When a real visitor would step to the door and `monster_free` and it has not been rolled before: roll `replacement_chance(board.npc_tasks_done)`. On success the imposter steps up in its name and `ImposterArrived` is published; the real visitor stays queued and is not rolled again for this return.
- While the imposter is at the door nobody else steps up. When it is resolved, the visitors then waiting become due at +`held_back_spacing`, +2x, +3x.
- Send away the imposter: `ImposterDismissed("sent_away")`. Let it in: `on_imposter_let_in(visitor)`.
- Send away a real NPC that opened with `FRIGHTENED_LINE`: `npcs.kill(npc)`, `NpcDied`, `Notice("A scream in the hallway. {name} is gone.")`, `board.reassign(npc, living)`; if nobody is alive and NPC tasks remain, `GameLost("No one is left to finish the work.")`.
- A real NPC sent away with a normal greeting can be replaced on its next return.

- [ ] **Step 1: Write failing tests** (`replace_base` 1.0 or 0.0 to force rolls):
  - `test_imposter_always_opens_frightened`; `test_no_replacement_at_zero`.
  - `test_only_one_at_a_time` (base 1.0, three returns: one imposter at the door, the others waiting and real).
  - `test_held_back_arrive_ten_seconds_apart` (after sending the imposter away at time T with two waiting besides the replaced one: knocks at T+10, T+20, T+30, each let in before the next).
  - `test_replaced_npc_returns_for_real_and_counts` (its task is done only after the real one is let in; that return was not replaced even at base 1.0).
  - `test_send_away_imposter_frees_the_monster` (`ImposterDismissed("sent_away")` published, `posing` false).
  - `test_frightened_real_npc_dies_and_tasks_move` (`frightened_line_chance=1.0`, base 0.0: status `dead`, its remaining tasks including the one in flight now belong to the living NPC with the fewest).
  - `test_last_npc_dying_loses`; `test_last_npc_dying_with_no_npc_tasks_left_does_not_lose`.
  - `test_sent_away_normal_npc_can_be_replaced_next_time`.
- [ ] **Step 2:** Run; expect failures. **Step 3:** Implement. **Step 4:** Suite green.
- [ ] **Step 5:** Commit `feat: replacement, held-back queue, deaths`.

### Task 11: The attack

**Files:** Create `facility/systems/attack.py`, `tests/test_attack.py`. Modify `facility/gameplay.py`, `facility/ui/hud.py`.

**Interfaces — Produces:**
- `attack.AttackSystem(registry, bus, placements, player, get_input, cfg, sprite_for)`: `begin(visitor)` (wired to `door.on_imposter_let_in`), `active: bool`, `time_left: float`, `rounds_left: int`, `spots: list[tuple[float, float, bool]]` (world x, y, hit), `times_let_in: int`.
- `begin`: the office door opens, the creature (no `BeamOnly`) stands on the office-side tile next to the door, time limit `max(attack_min_seconds, attack_seconds - attack_seconds_lost_per_entry * times_let_in)`, then `times_let_in += 1`. Three spots lie on the line through the creature perpendicular to the player-to-creature direction at offsets `-spread, 0, +spread`.
- `InputState.fire` during an attack uses a round; it hits the unhit spot with the smallest angular error if that error is at most `atan(attack_hit_radius / distance)`. All spots hit: creature removed, door closes, `ImposterDismissed("repelled")`, `Notice("It flees into the dark.")`. Time up or no rounds with a spot left: `GameLost("It was never one of yours.")`. `fire` outside an attack does nothing.
- HUD: handgun drawn while the player is in the office; during an attack the timer and rounds.

- [ ] **Step 1: Write failing tests** with a helper that turns the player to face a spot exactly:
  - `test_three_hits_repel` (aim and fire at each: `active` false, `ImposterDismissed("repelled")`, state `playing`).
  - `test_same_aim_cannot_hit_twice` (three shots at the middle spot: one hit, `rounds_left == 3`).
  - `test_timer_shrinks_and_floors` (limits on entries 1..5: 5.0, 4.0, 3.0, 2.0, 2.0).
  - `test_time_out_loses`; `test_six_misses_lose`; `test_seventh_shot_is_ignored`; `test_fire_without_attack_is_ignored` (60 firing steps in the hallway: no exception, `rounds_left` untouched, state `playing`).
  - `test_let_in_imposter_starts_attack` (through the door conversation with `replace_base=1.0`).
- [ ] **Step 2:** Run; expect failures. **Step 3:** Implement. **Step 4:** Suite green; manual check of milestone 4.
- [ ] **Step 5:** Commit `feat: the attack`.

---

## Milestone 5: the roaming monster

### Task 12: Monster patrol, light rule, chase

**Files:** Create `facility/systems/monster.py`, `tests/test_monster.py`. Modify `facility/gameplay.py`.

**Interfaces — Produces:**
- Monster entity: `Position, Body, MoveIntent, Sprite` (body of the last imitated NPC), plus a second entity with the creature sprite and `BeamOnly`, kept above it.
- `monster.MonsterSystem(registry, bus, queries, window, level, placements, player, light, cfg, rng, sprite_for)`: `state` in `"patrol" | "chase" | "investigate" | "absent"`, `goal: tuple[float, float] | None`. Starts on the waypoint farthest from the office door.
- Patrol: walk to a waypoint chosen by `rng` (never the current one) at `move_speed * monster_patrol_mult`, following `find_path`. Passable tiles: open floor outside `office_rect`, and door tiles whose door is open past `door_pass_open`, never the office door.
- Chase starts when `light.on` and distance <= `monster_sight_tiles` and `queries.line_of_sight` holds; speed `monster_chase_speed`; the goal is the player's position, refreshed each frame while those three hold. When they stop holding: `investigate` the last seen position, then `patrol`.
- `NoiseMade(x, y)`: `investigate` the passable tile nearest (x, y), unless chasing. No path to a goal: return to `patrol` with a new waypoint; if no waypoint is reachable, stand still.
- Within `monster_catch_radius` of the player and the player not in the office: `GameLost("It caught you in the dark.")`.
- `ImposterArrived`: state `absent`, both entities lose `Position`. `ImposterDismissed("sent_away")`: reappear on the waypoint nearest the office door. `"repelled"`: reappear on the farthest. Body sprite becomes the imitated NPC's.

- [ ] **Step 1: Write failing tests:**
  - `test_patrol_speed` (over 4 s on a straight leg it covers 6.0 tiles, within 0.2).
  - `test_dark_player_is_ignored` (player 5 tiles away in line of sight, light off, 3 s: state stays `patrol`).
  - `test_light_draws_it` (same, light on: `chase` within one step, distance shrinking).
  - `test_out_of_range_or_behind_a_wall_is_ignored` (light on at 11 tiles; light on round a corner).
  - `test_light_off_sends_it_to_last_seen_then_back_to_patrol`.
  - `test_chase_speed_is_between_walk_and_sprint` (`3.0 < monster_chase_speed < 5.1`; a walking player is caught, a sprinting one gains distance over 3 s).
  - `test_catch_loses`; `test_no_catch_inside_the_office`; `test_never_paths_into_the_office` (player in the office with the door open and light on for 20 s: the monster's tile is never inside `office_rect`).
  - `test_noise_draws_it_to_the_machine` (miss at m1: `investigate` with a goal within 2 tiles of the m1 door).
  - `test_no_route_keeps_patrolling` (goal sealed behind a shut door: no exception over 10 s, state `patrol`).
  - `test_absent_while_posing_and_back_after` (both dismissal kinds, checking the waypoint).
  - `test_creature_is_beam_only`.
- [ ] **Step 2:** Run; expect failures. **Step 3:** Implement. **Step 4:** Suite green.
- [ ] **Step 5:** Commit `feat: roaming monster`.

### Task 13: Whole-game runs and README

**Files:** Create `tests/test_full_game.py`. Modify `README.md`, `main.py` docstring.

- [ ] **Step 1: Write the tests**, driving only `InputState` and the public system methods on the station with a seeded rng: `test_win_run` (`replace_base=0.0`, flashlight never switched on: all 15 trips, 5 machines, the checklist, walk out: `won`); `test_lose_by_letting_it_in` (`replace_base=1.0`, let in, never fire: `lost`); `test_lose_in_the_hallway` (light on in front of the monster, stand still: `lost`); `test_golden_level_still_runs` (200 steps of `levels/facility` through `Game` draw the orb counter path without error).
- [ ] **Step 2:** Run the whole suite; all green, golden included.
- [ ] **Step 3:** README: controls (F light, Q clipboard, E, 1-5, left click, R), the rules in ten lines, the `entities` format, where each rule lives, and where to change numbers (`GameplayConfig`).
- [ ] **Step 4:** Play one full run with `python main.py`.
- [ ] **Step 5:** Commit `docs: rules and controls; whole-game tests`.
